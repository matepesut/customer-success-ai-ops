"""Deterministic checks for each stage output.

These run on every output for free and form the regression backbone. Each
returns (ok: bool, problems: list[str]). They validate shape, allowed values,
referential integrity, and routing consistency with the input signals.
"""
from __future__ import annotations
from .config import ROUTE_LABELS


def _need(obj, keys):
    return [f"missing '{k}'" for k in keys if k not in obj or obj[k] in (None, "")]


def check_monitoring(o):
    p = _need(o, ["account_id", "risk_level", "risk_score", "trajectory",
                  "primary_driver", "headline"])
    if o.get("risk_level") not in ("low", "medium", "high"):
        p.append("risk_level not in {low,medium,high}")
    if not isinstance(o.get("risk_score"), (int, float)) or not (0 <= o.get("risk_score", -1) <= 100):
        p.append("risk_score out of 0-100")
    if o.get("trajectory") not in ("improving", "stable", "declining"):
        p.append("trajectory invalid")
    return (not p), p


def check_deep_review(o):
    p = _need(o, ["account_id", "risk_level", "root_cause_hypotheses",
                  "recovery_plan", "expansion_thesis", "confidence", "headline"])
    if o.get("risk_level") not in ("low", "medium", "high"):
        p.append("risk_level invalid")
    if not o.get("root_cause_hypotheses"):
        p.append("no root-cause hypotheses")
    if not o.get("recovery_plan"):
        p.append("no recovery plan")
    c = o.get("confidence")
    if not isinstance(c, (int, float)) or not (0 <= c <= 1):
        p.append("confidence out of 0-1")
    return (not p), p


def check_forecasting(o):
    p = _need(o, ["account_id", "renewal_risk", "renewal_forecast",
                  "expansion_potential", "recommended_action", "confidence"])
    if o.get("renewal_risk") not in ("low", "medium", "high"):
        p.append("renewal_risk invalid")
    if o.get("expansion_potential") not in ("none", "low", "medium", "high"):
        p.append("expansion_potential invalid")
    for fld in ("forecast_arr_at_risk", "expansion_arr_upside"):
        if not isinstance(o.get(fld), (int, float)) or o.get(fld) < 0:
            p.append(f"{fld} not a non-negative number")
    return (not p), p


def check_outcome(o, valid_ids):
    p = _need(o, ["metric", "target", "baseline_value", "current_value", "lift",
                  "verdict", "next_step", "accounts"])
    if "on_track" not in o:
        p.append("missing on_track")
    for a in o.get("accounts", []):
        if a not in valid_ids:
            p.append(f"outcome references unknown account {a}")
    # lift must equal current - baseline (internal consistency)
    try:
        if abs((o["current_value"] - o["baseline_value"]) - o["lift"]) > 0.11:
            p.append("lift != current - baseline")
    except Exception:
        p.append("non-numeric outcome values")
    return (not p), p


def check_prioritization(o, valid_ids):
    p = _need(o, ["top_attention", "portfolio_patterns", "watchlist"])
    for t in o.get("top_attention", []):
        if t.get("account_id") not in valid_ids:
            p.append(f"top_attention references unknown account {t.get('account_id')}")
        if not t.get("suggested_play"):
            p.append("top_attention item missing suggested_play")
    for pat in o.get("portfolio_patterns", []):
        if len(pat.get("account_ids", [])) < 2:
            p.append("portfolio pattern with <2 accounts")
    return (not p), p


def check_inbound(o, ctx):
    p = _need(o, ["route", "owner", "rationale", "sla_hours", "customer_reply"])
    if o.get("route") not in ROUTE_LABELS:
        p.append(f"route '{o.get('route')}' not in {ROUTE_LABELS}")
    # routing consistency guardrail
    sev = o.get("severity_assessment", "").lower()
    if "high" in sev and "frustrated" in sev and o.get("route") != "escalate":
        p.append("High+frustrated should escalate")
    if "low" in sev and o.get("route") == "escalate":
        p.append("Low severity should not escalate")
    if not isinstance(o.get("sla_hours"), int):
        p.append("sla_hours not an int")
    return (not p), p


def check_checkin(o, ctx):
    p = _need(o, ["objective", "talking_points", "desired_outcome",
                  "post_call_followups"])
    if not o.get("talking_points"):
        p.append("no talking points")
    # continuity (QS006): if prior calls had follow-ups, they must be carried
    prior = [c for c in ctx["recent_calls"] if c.get("follow_up_items")]
    if prior and not o.get("carried_forward"):
        p.append("prior follow-ups not carried forward")
    return (not p), p


def check_quality(o):
    p = _need(o, ["scores", "overall_score", "verdict", "route_to"])
    if o.get("verdict") not in ("approve", "revise", "reject"):
        p.append("verdict invalid")
    if not (1 <= o.get("overall_score", 0) <= 5):
        p.append("overall_score out of 1-5")
    if not o.get("scores"):
        p.append("no per-standard scores")
    return (not p), p


def check_intervention(o, valid_ids):
    p = _need(o, ["segment", "root_cause", "intervention", "success_metric",
                  "target", "measurement_window_days", "accounts"])
    if not o.get("accounts"):
        p.append("intervention targets no accounts")
    for a in o.get("accounts", []):
        if a not in valid_ids:
            p.append(f"intervention references unknown account {a}")
    if not isinstance(o.get("measurement_window_days"), int):
        p.append("measurement_window_days not an int")
    return (not p), p


def check_escalation(o):
    p = _need(o, ["severity", "page", "immediate_actions", "exec_comms",
                  "eta_hours"])
    if o.get("severity") not in ("P1", "P2", "P3"):
        p.append("severity not P1/P2/P3")
    if not o.get("page"):
        p.append("no one paged")
    if not o.get("immediate_actions"):
        p.append("no immediate actions")
    return (not p), p
