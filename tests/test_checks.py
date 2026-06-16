"""Eval / quality-check regression tests (deterministic backbone).

Run: python -m pytest -q
These pin the routing guardrails, schema validation, and the quality-review
rubric behavior on the real synthetic data.
"""
from __future__ import annotations
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from workflow import data as datamod, simulate, checks
from workflow.data import account_context
from workflow.run import evaluate_gate
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import run_evals


# --- measured eval vs golden labels (T-E) -----------------------------------
def test_evalset_meets_threshold_and_surfaces_disagreement():
    m = run_evals.run_evalset()
    assert m["min_accuracy"] >= 0.80, m
    assert m["routing"]["n"] == 12 and m["verdicts"]["n"] == 8
    # the golden set intentionally encodes human-vs-heuristic disagreements
    assert len(m["disagreements"]) >= 1, "eval should surface real disagreements"


# --- regression gate (T-A) --------------------------------------------------
def test_gate_passes_clean_run():
    ok, msgs = evaluate_gate(total_check_fails=0, judge_pass=18, judge_total=20)
    assert ok and not msgs


def test_gate_fails_on_check_failure():
    ok, msgs = evaluate_gate(total_check_fails=3, judge_pass=20, judge_total=20)
    assert not ok and any("check failure" in m for m in msgs)


def test_gate_fails_on_low_judge_rate():
    ok, msgs = evaluate_gate(total_check_fails=0, judge_pass=1, judge_total=20)
    assert not ok and any("judge pass-rate" in m for m in msgs)


def _ctx(aid):
    d = datamod.load_all()
    a = next(x for x in d["accounts"] if x["account_id"] == aid)
    return account_context(a, d), d


# --- deterministic checks reject malformed output ---------------------------
def test_monitoring_check_rejects_bad_risk_level():
    ok, problems = checks.check_monitoring(
        {"account_id": "A001", "risk_level": "critical", "risk_score": 50,
         "trajectory": "declining", "primary_driver": "x", "headline": "h"})
    assert not ok and any("risk_level" in p for p in problems)


def test_inbound_check_rejects_low_severity_escalation():
    ok, problems = checks.check_inbound(
        {"route": "escalate", "owner": "x", "rationale": "r", "sla_hours": 4,
         "customer_reply": "c", "severity_assessment": "low / neutral"}, {})
    assert not ok and any("Low severity" in p for p in problems)


# --- deep-review tier produces a differentiated, valid product (T-D) --------
def test_deep_review_is_differentiated_and_valid():
    ctx, d = _ctx("A008")  # high-risk enterprise -> should get a recovery plan
    out = simulate.deep_review(ctx)
    ok, problems = checks.check_deep_review(out)
    assert ok, problems
    # schema is richer than the monitoring scan, not a duplicate
    assert out["root_cause_hypotheses"] and out["recovery_plan"]
    assert "expansion_thesis" in out and 0 <= out["confidence"] <= 1
    mon = simulate.monitoring(ctx)
    assert set(out) != set(mon), "deep_review must differ from monitoring schema"


# --- routing consistency on real tickets ------------------------------------
def test_high_frustrated_escalates():
    ctx, d = _ctx("A008")  # Harbor Insurance, enterprise, renewal soon
    t = next(x for x in d["tickets"] if x["ticket_id"] == "T001")  # High/frustrated
    out = simulate.inbound(t, ctx)
    assert out["route"] == "escalate"
    ok, problems = checks.check_inbound(out, ctx)
    assert ok, problems


def test_low_enablement_resolves_now():
    ctx, d = _ctx("A012")
    t = next(x for x in d["tickets"] if x["ticket_id"] == "T005")  # Low/neutral
    out = simulate.inbound(t, ctx)
    assert out["route"] == "resolve_now"


# --- quality review flags the known-weak drafts -----------------------------
def test_quality_flags_vague_executive_update():
    ctx, d = _ctx("A008")
    o = next(x for x in d["outputs"] if x["output_id"] == "O001")  # vague
    out = simulate.quality(o, d["standards"], ctx)
    assert out["verdict"] in ("revise", "reject")
    assert "QS002" in [s["standard_id"] for s in out["scores"] if not s["pass"]]


def test_quality_flags_overstated_risk_note():
    ctx, d = _ctx("A010")
    o = next(x for x in d["outputs"] if x["output_id"] == "O006")  # overstates churn
    out = simulate.quality(o, d["standards"], ctx)
    failed = [s["standard_id"] for s in out["scores"] if not s["pass"]]
    assert "QS003" in failed


# --- quality review QS005 escalation judgment (no longer a no-op) ------------
def test_quality_qs005_flags_over_escalation():
    ctx, d = _ctx("A013")  # Mosaic Labs: health 91, 0 tickets — clearly low-risk
    row = {"output_id": "MOCK1", "account_id": "A013",
           "output_type": "Routine status update",
           "draft_text": "We are escalating this to engineering leadership urgently.",
           "intended_customer_action": "routine note",
           "quality_standard_ids": "QS002;QS005"}
    out = simulate.quality(row, d["standards"], ctx)
    failed = [s["standard_id"] for s in out["scores"] if not s["pass"]]
    assert "QS005" in failed, "over-escalating a healthy account must fail QS005"


def test_quality_qs005_passes_appropriate_escalation():
    ctx, d = _ctx("A015")
    o = next(x for x in d["outputs"] if x["output_id"] == "O008")  # escalates to product
    out = simulate.quality(o, d["standards"], ctx)
    s5 = [s for s in out["scores"] if s["standard_id"] == "QS005"]
    assert s5 and s5[0]["pass"], "appropriate escalation must pass QS005"


# --- check-in continuity (QS006) --------------------------------------------
def test_checkin_carries_forward_prior_followups():
    ctx, d = _ctx("A008")
    c = next(x for x in d["checkins"] if x["account_id"] == "A008")
    out = simulate.checkin(c, ctx)
    ok, problems = checks.check_checkin(out, ctx)
    assert ok, problems
    assert out["carried_forward"], "must carry forward prior follow-ups"


# --- revenue workflows (T-F) ------------------------------------------------
def test_forecasting_valid_and_quantified():
    ctx, d = _ctx("A008")  # enterprise, renewal soon, declining
    out = simulate.forecasting(ctx)
    ok, problems = checks.check_forecasting(out)
    assert ok, problems
    assert out["renewal_risk"] in ("low", "medium", "high")
    assert out["forecast_arr_at_risk"] >= 0 and out["expansion_arr_upside"] >= 0


def test_outcome_measures_lift_consistently():
    plan = {"segment": "seg", "success_metric": "median health", "target": "+8 points",
            "measurement_window_days": 28, "accounts": ["A008", "A014"]}
    snaps = [{"account_id": "A008", "baseline_health": 66, "current_health": 48},
             {"account_id": "A014", "baseline_health": 71, "current_health": 52}]
    out = simulate.outcome(plan, snaps)
    valid = {"A008", "A014"}
    ok, problems = checks.check_outcome(out, valid)
    assert ok, problems
    assert abs((out["current_value"] - out["baseline_value"]) - out["lift"]) <= 0.11


# --- live-mode correctness (T-B), exercised via a mocked API ----------------
class _FakeUsage:
    def __init__(self, inp, out, read=0, create=0):
        self.input_tokens = inp
        self.output_tokens = out
        self.cache_read_input_tokens = read
        self.cache_creation_input_tokens = create


def test_live_cost_uses_only_confirmed_cache_tokens(monkeypatch):
    import workflow.llm as llm
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(llm, "_live_complete",
                        lambda *a, **k: ("{}", _FakeUsage(500, 80, read=600)))
    _, res = llm.complete("monitoring", "Claude Haiku 4.5", "sys", "usr",
                          {"account_id": "A1"}, cacheable_prefix="PLAYBOOK")
    assert res.mode == "live"
    assert res.cached_input_tokens == 600                 # only confirmed cache reads
    expected = (500 * 1 + 600 * 1 * 0.10 + 80 * 5) / 1e6  # read at 10%, no write
    assert abs(res.cost_usd - expected) < 1e-9


def test_live_monitoring_injects_account_id(monkeypatch):
    import workflow.llm as llm
    from workflow import stages
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    # model returns valid monitoring JSON but OMITS account_id (as a real API would)
    body = ('{"risk_level":"low","risk_score":5,"trajectory":"stable",'
            '"primary_driver":"x","headline":"h"}')
    monkeypatch.setattr(llm, "_live_complete",
                        lambda *a, **k: (body, _FakeUsage(400, 60)))
    d = datamod.load_all()
    outs, meter = stages.run_pipeline(d, seed=1, standards=d["standards"])
    assert all(r["output"].get("account_id") for r in outs["monitoring"])
    assert meter.checks["monitoring"]["fail"] == 0       # checks pass in live mode


# --- batch-API projection (T-G) ---------------------------------------------
def test_batch_projection_discounts_only_eligible_stages():
    from workflow.stages import run_pipeline
    from workflow.report import aggregate
    d = datamod.load_all()
    _, meter = run_pipeline(d, seed=1, standards=d["standards"])
    agg = aggregate([meter], len(d["accounts"]))
    assert agg["batch_annual_cost_usd"] < agg["annual_cost_usd"]
    # an eligible offline stage is halved; a timely stage is not
    assert agg["stages"]["monitoring"]["batch_eligible"] is True
    assert agg["stages"]["escalation"]["batch_eligible"] is False
    mon = agg["stages"]["monitoring"]
    assert abs(mon["batch_annual_cost_usd"] - mon["annual_cost_usd"] * 0.5) < 0.01
    esc = agg["stages"]["escalation"]
    assert esc["batch_annual_cost_usd"] == esc["annual_cost_usd"]


# --- escalation package shape -----------------------------------------------
def test_escalation_package_valid():
    ctx, d = _ctx("A008")
    out = simulate.escalation("SSO blockers", ctx)
    ok, problems = checks.check_escalation(out)
    assert ok, problems
    assert out["severity"] in ("P1", "P2", "P3")
