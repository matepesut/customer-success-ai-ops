"""Stage orchestration: build prompt -> call model -> parse -> check -> meter.

One `run_pipeline` call = one full end-to-end run over the dataset.
"""
from __future__ import annotations
import json
from collections import defaultdict
from . import prompts, simulate, checks
from .config import STAGES
from .data import account_context
from .llm import complete, embed


class Meter:
    """Accumulates LLMResults per stage and per-item check outcomes."""
    def __init__(self):
        self.calls = defaultdict(list)        # stage -> [LLMResult]
        self.checks = defaultdict(lambda: {"pass": 0, "fail": 0, "problems": []})
        self.mode = "simulated"

    def add(self, res):
        self.calls[res.stage].append(res)
        self.mode = res.mode

    def add_check(self, stage, ok, problems):
        rec = self.checks[stage]
        rec["pass" if ok else "fail"] += 1
        if not ok:
            rec["problems"].extend(problems)

    def stage_totals(self):
        out = {}
        for stage, results in self.calls.items():
            out[stage] = {
                "calls": len(results),
                "input_tokens": sum(r.input_tokens for r in results),
                "output_tokens": sum(r.output_tokens for r in results),
                "cost_usd": round(sum(r.cost_usd for r in results), 6),
                "model": results[0].model if results else None,
            }
        return out


def _parse(text, fallback):
    """Parse JSON from model text; fall back to the simulated dict on failure."""
    try:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
    except Exception:
        pass
    return fallback


def run_pipeline(data, seed, standards):
    meter = Meter()
    accounts = data["accounts"]
    valid_ids = {a["account_id"] for a in accounts}
    outputs = {}

    # 1) Memory / context retrieval -----------------------------------------
    contexts = {}
    for a in accounts:
        ctx = account_context(a, data)
        contexts[a["account_id"]] = ctx
        meter.add(embed("retrieval", STAGES["retrieval"]["model"],
                        json.dumps(prompts._ctx_block(ctx))))
    outputs["retrieval"] = {"accounts_indexed": len(contexts)}

    # 2) Account monitoring --------------------------------------------------
    summaries = []
    mon_results = []
    for aid, ctx in contexts.items():
        sys, usr = prompts.monitoring(ctx)
        sim = simulate.monitoring(ctx, seed)
        text, res = complete("monitoring", STAGES["monitoring"]["model"],
                             sys, usr, sim, max_tokens=350,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        out = _parse(text, sim)
        # Re-inject context FACTS the downstream ranking needs (the model schema
        # returns judgment, not these CRM fields) so live mode works like sim.
        out["account_id"] = aid
        out["primary_driver"] = ctx["notes"]
        out["contract_value"] = ctx["contract_value"]
        out["days_to_renewal"] = ctx["days_to_renewal"]
        ok, probs = checks.check_monitoring(out)
        meter.add_check("monitoring", ok, probs)
        summaries.append(out)
        mon_results.append({"output": out, "check_ok": ok, "problems": probs})
    outputs["monitoring"] = mon_results

    # 2b) Tiered deep-review on at-risk + high-value accounts (Sonnet) -------
    deep_results = []
    subset = [s for s in summaries
              if s["risk_level"] in ("high", "medium")
              or s["contract_value"] >= 100_000]
    for s in subset:
        ctx = contexts[s["account_id"]]
        sys, usr = prompts.deep_review(ctx)   # distinct deeper-analysis product
        sim = simulate.deep_review(ctx, seed)
        text, res = complete("deep_review", STAGES["deep_review"]["model"],
                             sys, usr, sim, max_tokens=900,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        out = _parse(text, sim)
        out["account_id"] = ctx["account_id"]   # re-inject for live mode
        ok, probs = checks.check_deep_review(out)
        meter.add_check("deep_review", ok, probs)
        deep_results.append({"output": out, "check_ok": ok, "problems": probs})
    outputs["deep_review"] = deep_results

    # 2c) Renewal/expansion forecasting (accounts near renewal or w/ signal) --
    fc_results = []
    fc_subset = [c for c in contexts.values()
                 if (c["days_to_renewal"] is not None and c["days_to_renewal"] < 120)
                 or c["expansion_signal"] in ("medium", "high")]
    for ctx in fc_subset:
        sys, usr = prompts.forecasting(ctx)
        sim = simulate.forecasting(ctx, seed)
        text, res = complete("forecasting", STAGES["forecasting"]["model"],
                             sys, usr, sim, max_tokens=400,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        out = _parse(text, sim)
        out["account_id"] = ctx["account_id"]
        ok, probs = checks.check_forecasting(out)
        meter.add_check("forecasting", ok, probs)
        fc_results.append({"output": out, "check_ok": ok, "problems": probs})
    outputs["forecasting"] = fc_results

    # 3) Prioritization ------------------------------------------------------
    compact = [{"account_id": s["account_id"], "risk_level": s["risk_level"],
                "risk_score": s["risk_score"], "contract_value": s["contract_value"],
                "days_to_renewal": s["days_to_renewal"],
                "primary_driver": s["primary_driver"]} for s in summaries]
    sys, usr = prompts.prioritization(compact)
    sim = simulate.prioritization(summaries, seed)
    text, res = complete("prioritization", STAGES["prioritization"]["model"],
                         sys, usr, sim, max_tokens=700,
                             cacheable_prefix=prompts.PLAYBOOK)
    meter.add(res)
    prio = _parse(text, sim)
    ok, probs = checks.check_prioritization(prio, valid_ids)
    meter.add_check("prioritization", ok, probs)
    outputs["prioritization"] = {"output": prio, "check_ok": ok, "problems": probs}

    # 4) Inbound issue handling ---------------------------------------------
    inbound_results = []
    escalated_tickets = []
    for t in data["tickets"]:
        ctx = contexts.get(t["account_id"])
        if ctx is None:
            continue  # unknown account: skip, don't crash
        sys, usr = prompts.inbound(t, ctx)
        sim = simulate.inbound(t, ctx, seed)
        text, res = complete("inbound", STAGES["inbound"]["model"],
                             sys, usr, sim, max_tokens=350,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        out = _parse(text, sim)
        ok, probs = checks.check_inbound(out, ctx)
        meter.add_check("inbound", ok, probs)
        inbound_results.append({"output": out, "check_ok": ok, "problems": probs})
        if out.get("route") == "escalate":
            escalated_tickets.append((t, ctx))
    outputs["inbound"] = inbound_results

    # 5) Customer check-in support ------------------------------------------
    checkin_results = []
    for c in data["checkins"]:
        ctx = contexts.get(c["account_id"])
        if ctx is None:
            continue
        sys, usr = prompts.checkin(c, ctx)
        sim = simulate.checkin(c, ctx, seed)
        text, res = complete("checkin", STAGES["checkin"]["model"],
                             sys, usr, sim, max_tokens=600,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        out = _parse(text, sim)
        ok, probs = checks.check_checkin(out, ctx)
        meter.add_check("checkin", ok, probs)
        checkin_results.append({"output": out, "check_ok": ok, "problems": probs})
    outputs["checkin"] = checkin_results

    # 6) Output quality review ----------------------------------------------
    quality_results = []
    for o in data["outputs"]:
        ctx = contexts.get(o["account_id"])
        if ctx is None:
            continue
        sys, usr = prompts.quality(o, standards, ctx)
        sim = simulate.quality(o, standards, ctx, seed)
        text, res = complete("quality", STAGES["quality"]["model"],
                             sys, usr, sim, max_tokens=500,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        out = _parse(text, sim)
        ok, probs = checks.check_quality(out)
        meter.add_check("quality", ok, probs)
        quality_results.append({"output": out, "check_ok": ok, "problems": probs})
    outputs["quality"] = quality_results

    # 7) Targeted intervention planning -------------------------------------
    declining = [s for s in summaries
                 if s["risk_level"] == "high" and s["trajectory"] == "declining"]
    if declining:
        members = [{"account_id": s["account_id"],
                    "contract_value": s["contract_value"],
                    "primary_driver": s["primary_driver"]} for s in declining]
        seg = "High-risk declining accounts"
        sys, usr = prompts.intervention(seg, members)
        sim = simulate.intervention(seg, members, seed)
        text, res = complete("intervention", STAGES["intervention"]["model"],
                             sys, usr, sim, max_tokens=700,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        plan = _parse(text, sim)
        ok, probs = checks.check_intervention(plan, valid_ids)
        meter.add_check("intervention", ok, probs)
        outputs["intervention"] = {"output": plan, "check_ok": ok, "problems": probs}

        # 7b) Outcome measurement: re-score the segment vs the success metric.
        snapshots = [{"account_id": s["account_id"],
                      "baseline_health": contexts[s["account_id"]]["previous_health_score"],
                      "current_health": contexts[s["account_id"]]["health_score"]}
                     for s in declining]
        sys, usr = prompts.outcome(plan, snapshots)
        sim = simulate.outcome(plan, snapshots, seed)
        text, res = complete("outcome", STAGES["outcome"]["model"],
                             sys, usr, sim, max_tokens=400,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        oc = _parse(text, sim)
        ok, probs = checks.check_outcome(oc, valid_ids)
        meter.add_check("outcome", ok, probs)
        outputs["outcome"] = {"output": oc, "check_ok": ok, "problems": probs}

    # 8) 24/7 responsiveness / escalation -----------------------------------
    esc_results = []
    for t, ctx in escalated_tickets:
        trigger = f"Ticket {t['ticket_id']}: {t['issue_summary']}"
        sys, usr = prompts.escalation(trigger, ctx)
        sim = simulate.escalation(trigger, ctx, seed)
        text, res = complete("escalation", STAGES["escalation"]["model"],
                             sys, usr, sim, max_tokens=500,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        out = _parse(text, sim)
        ok, probs = checks.check_escalation(out)
        meter.add_check("escalation", ok, probs)
        esc_results.append({"output": out, "check_ok": ok, "problems": probs})
    outputs["escalation"] = esc_results

    # 9) Evaluation / QA: LLM-as-judge over a sample ------------------------
    judged = []
    sample = ([("monitoring", r["output"]) for r in mon_results[:3]]
              + [("inbound", r["output"]) for r in inbound_results[:3]]
              + [("checkin", r["output"]) for r in checkin_results[:2]]
              + [("quality", r["output"]) for r in quality_results[:2]])
    for stage_name, obj in sample:
        sys, usr = prompts.judge(stage_name, obj, standards)
        sim = simulate.judge(stage_name, obj, standards, seed)
        text, res = complete("evaluation", STAGES["evaluation"]["model"],
                             sys, usr, sim, max_tokens=300,
                             cacheable_prefix=prompts.PLAYBOOK)
        meter.add(res)
        out = _parse(text, sim)
        judged.append(out)
    outputs["evaluation"] = judged

    return outputs, meter
