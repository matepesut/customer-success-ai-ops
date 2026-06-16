"""Actual prompt templates used across the workflow.

Each builder returns (system, user). Prompts request strict JSON so live-mode
output parses into the same structure the simulator produces. Account context is
injected as compact JSON so token counts reflect a realistic production prompt.
"""
from __future__ import annotations
import json

# Shared operating playbook (~650 tokens) prepended to every reasoning stage's
# system prompt. It is a stable prefix, so in the RUN measurement it is billed at
# the cached-read rate (llm.complete). NOTE: the annual Token Math estimate
# (report.py) is computed CONSERVATIVELY without the cache discount; caching is
# carried as an Optimized-scenario lever, not as a base-case dependency.
PLAYBOOK = """\
# Customer Success AI Operating Playbook (v1)

You operate a portfolio of ~750 B2B SaaS accounts. Your job is to keep accounts
healthy, surface churn risk and expansion early, resolve or route inbound
issues, prepare and follow up customer conversations, review output quality, and
design interventions when a segment's outcomes slip. You are accurate, specific,
and concise. You never invent data; if a signal is absent you say so.

## Health model
- Health score (0-100) blends adoption, support load, sentiment/NPS, and stage.
- A negative health_delta or a 'declining' usage_trend is a leading churn signal.
- Renewal proximity amplifies risk: <60 days to renewal escalates any open risk.
- Expansion is credible only when adoption is growing AND sentiment is positive.

## Risk levels
- high: material churn/renewal/implementation risk needing CSM action now.
- medium: watch; a defined play within the week.
- low: stable; routine cadence. Do NOT inflate low-risk issues to high.

## Routing policy (inbound issues)
- resolve_now: low severity, enablement/how-to, no specialist required.
- scheduled_follow_up: medium severity, or needs prep/coordination.
- escalate: high severity; OR frustrated/negative sentiment on a high-value or
  renewal-imminent account; OR requires a specialist (eng, security, product).

## Quality standards (apply only those requested)
- QS001 Customer-specific context: references this account's situation/history/goal.
- QS002 Actionability: concrete next step, owner/path, and timing.
- QS003 Risk accuracy: material risks named, low-risk items not overstated.
- QS004 Tone & clarity: concise, professional, fit for customer or internal use.
- QS005 Escalation judgment: escalate urgent/specialist; avoid needless escalation.
- QS006 Follow-up continuity: carry forward prior commitments; don't drop them.

## Escalation
- P1: high-value account down/blocked, or churn imminent. Page eng + CS leadership.
- P2: significant impact, workaround exists. P3: contained, low blast radius.
- Always include an exec-comms line and an ETA.

## Output contract
- Respond with STRICT JSON matching the schema in the stage instruction. No prose
  outside JSON. Use the account's real numbers. Prefer specifics over generalities.

## Worked example (account monitoring)
Input signals: health 48 (prev 66, delta -18), usage declining, 9 open tickets,
NPS 2, renewal in 39 days, note 'SSO blockers delaying launch'.
Good output:
{"risk_level":"high","risk_score":86,"trajectory":"declining",
"primary_driver":"SSO implementation blockers stalling rollout; adoption falling
with renewal <60d","expansion_opportunity":false,"renewal_watch":true,
"headline":"High risk: implementation-blocked enterprise account near renewal"}
Why: multiple converging negative signals + renewal proximity => high, with the
specific driver named and renewal_watch set. It does not propose expansion.
"""

_SEP = "\n\n"


def _ctx_block(ctx):
    """Compact, model-facing view of an account (the retrieved memory)."""
    keep = {
        "account_id": ctx["account_id"], "name": ctx["account_name"],
        "segment": ctx["segment"], "contract_value": ctx["contract_value"],
        "days_to_renewal": ctx["days_to_renewal"], "health": ctx["health_score"],
        "health_delta": ctx["health_delta"], "usage_trend": ctx["usage_trend"],
        "nps": ctx["nps_score"], "expansion_signal": ctx["expansion_signal"],
        "open_tickets_30d": ctx["ticket_count_30d"], "notes": ctx["notes"],
        "usage_series": [
            {"d": u["event_date"], "active": u["active_users"],
             "power": u["key_feature_users"]}
            for u in ctx.get("usage_for_prompt", ctx["usage_series"])
        ],
        "open_tickets": [
            {"sev": t["severity"], "sentiment": t["customer_sentiment"],
             "issue": t["issue_summary"], "frontline_notes": t["frontline_notes"],
             "status": t["current_status"], "received": t["date_received"]}
            for t in ctx["open_tickets"]
        ],
        "recent_calls": [
            {"date": c["call_date"], "participants": c["participants"],
             "summary": c["summary"], "goal": c["customer_goal"],
             "blocker": c["risk_or_blocker"], "follow_up": c["follow_up_items"]}
            for c in ctx["recent_calls"]
        ],
    }
    return json.dumps(keep, indent=0)


# --- Account monitoring ------------------------------------------------------
def monitoring(ctx):
    system = PLAYBOOK + _SEP + (
        "You are a senior Customer Success analyst. Assess ONE account's health "
        "from CRM, product-usage, support, and call data. Be specific and cite "
        "the concrete driver. Do not overstate low-risk issues. "
        "Respond ONLY with JSON: {risk_level: low|medium|high, risk_score: 0-100, "
        "trajectory: improving|stable|declining, primary_driver: str, "
        "expansion_opportunity: bool, renewal_watch: bool, headline: str}."
    )
    user = "Assess this account and return the JSON.\n\nACCOUNT:\n" + _ctx_block(ctx)
    return system, user


# --- Account deep-dive (tier 2, at-risk + high-value) -----------------------
def deep_review(ctx):
    system = PLAYBOOK + _SEP + (
        "You are a senior CSM doing a STRATEGIC deep-dive on a priority account "
        "(this is the second analytical tier above the daily scan). Go beyond a "
        "risk score: form root-cause hypotheses, a concrete recovery plan with "
        "owners/timing, an expansion thesis, and a stakeholder-risk read, and "
        "state your confidence. Respond ONLY with JSON: {risk_level: "
        "low|medium|high, risk_score: 0-100, trajectory: improving|stable|"
        "declining, root_cause_hypotheses: [str], recovery_plan: [str], "
        "expansion_thesis: str, stakeholder_risk: str, confidence: 0-1, "
        "headline: str}."
    )
    user = "Deep-dive this priority account and return the JSON.\n\nACCOUNT:\n" + _ctx_block(ctx)
    return system, user


# --- Renewal/expansion forecasting ------------------------------------------
def forecasting(ctx):
    system = PLAYBOOK + _SEP + (
        "You are a CS revenue analyst. Produce a forward-looking renewal-risk and "
        "expansion forecast for ONE account from its health trajectory, usage, "
        "renewal proximity, and expansion signal. Quantify ARR at risk and "
        "expansion upside. Respond ONLY with JSON: {renewal_risk: low|medium|high, "
        "renewal_forecast: str, forecast_arr_at_risk: int, expansion_potential: "
        "none|low|medium|high, expansion_arr_upside: int, recommended_action: str, "
        "confidence: 0-1}."
    )
    user = "Forecast this account and return the JSON.\n\nACCOUNT:\n" + _ctx_block(ctx)
    return system, user


# --- Intervention outcome measurement ---------------------------------------
def outcome(plan, member_snapshots):
    system = PLAYBOOK + _SEP + (
        "You measure whether a deployed intervention worked. Given the plan's "
        "success metric and target plus before/after account snapshots, compute "
        "the lift, judge on/off track, and recommend the next step. Respond ONLY "
        "with JSON: {metric: str, target: str, baseline_value: number, "
        "current_value: number, lift: number, on_track: bool, verdict: str, "
        "next_step: str, accounts: [account_id]}."
    )
    user = (
        "PLAN:\n" + json.dumps({"segment": plan.get("segment"),
                                "success_metric": plan.get("success_metric"),
                                "target": plan.get("target"),
                                "window_days": plan.get("measurement_window_days"),
                                "accounts": plan.get("accounts")}, indent=0)
        + "\n\nMEMBER SNAPSHOTS (before/after):\n"
        + json.dumps(member_snapshots, indent=0)
        + "\n\nReturn the outcome-measurement JSON."
    )
    return system, user


# --- Prioritization ----------------------------------------------------------
def prioritization(summaries):
    system = PLAYBOOK + _SEP + (
        "You are the CS portfolio lead. Given per-account risk summaries, decide "
        "where attention is needed TODAY and detect portfolio-level patterns "
        "(shared root causes across accounts). Rank by a blend of risk, contract "
        "value, and renewal proximity. Respond ONLY with JSON: {top_attention: "
        "[{account_id, reason, suggested_play}], portfolio_patterns: "
        "[{pattern, account_ids, recommended_action}], watchlist: [account_id]}."
    )
    user = ("Per-account summaries:\n" + json.dumps(summaries, indent=0)
            + "\n\nReturn the prioritization JSON.")
    return system, user


# --- Inbound issue handling --------------------------------------------------
def inbound(ticket, ctx):
    system = PLAYBOOK + _SEP + (
        "You triage inbound account issues. Choose exactly one route: "
        "'resolve_now' (low-sev, enablement, no specialist needed), "
        "'scheduled_follow_up' (medium-sev or needs prep), or 'escalate' "
        "(high-sev, or frustrated/negative on a high-value/renewal-risk account, "
        "or needs a specialist). Respond ONLY with JSON: {route: "
        "resolve_now|scheduled_follow_up|escalate, severity_assessment: str, "
        "rationale: str, owner: str, sla_hours: int, customer_reply: str}."
    )
    user = (
        "TICKET:\n" + json.dumps({
            "id": ticket["ticket_id"], "severity": ticket["severity"],
            "sentiment": ticket["customer_sentiment"],
            "issue": ticket["issue_summary"],
            "frontline_notes": ticket["frontline_notes"],
        }, indent=0)
        + "\n\nACCOUNT CONTEXT:\n" + _ctx_block(ctx)
        + "\n\nReturn the routing JSON."
    )
    return system, user


# --- Customer check-in support ----------------------------------------------
def checkin(checkin_row, ctx):
    system = PLAYBOOK + _SEP + (
        "You prepare a CSM check-in brief. Carry forward unresolved follow-ups "
        "from prior calls (continuity), cover every scheduled topic, and give "
        "concrete talking points and an outcome goal. Respond ONLY with JSON: "
        "{objective: str, talking_points: [str], carried_forward: [str], "
        "questions_to_ask: [str], risks: [str], desired_outcome: str, "
        "post_call_followups: [str]}."
    )
    user = (
        "CHECK-IN:\n" + json.dumps({
            "type": checkin_row["checkin_type"],
            "priority": checkin_row["priority"],
            "topics": checkin_row["topics_to_cover"],
            "date": checkin_row["scheduled_date"],
        }, indent=0)
        + "\n\nACCOUNT CONTEXT (incl. prior calls):\n" + _ctx_block(ctx)
        + "\n\nReturn the check-in brief JSON."
    )
    return system, user


# --- Output quality review ---------------------------------------------------
def quality(output_row, standards, ctx):
    rubric = {s["standard_id"]: s["description"] for s in standards
              if s["standard_id"] in output_row["quality_standard_ids"].split(";")}
    system = PLAYBOOK + _SEP + (
        "You are a QA reviewer for customer-facing CSM outputs. Score the draft "
        "against ONLY the listed quality standards. For each standard return "
        "pass true/false and a one-line reason. Then give an overall verdict and "
        "route corrections if it fails. Respond ONLY with JSON: {scores: "
        "[{standard_id, pass, reason}], overall_score: 1-5, verdict: "
        "approve|revise|reject, correction_needed: str, route_to: str}."
    )
    user = (
        "DRAFT (" + output_row["output_type"] + "):\n" + output_row["draft_text"]
        + "\n\nINTENDED ACTION: " + output_row["intended_customer_action"]
        + "\n\nSTANDARDS TO APPLY:\n" + json.dumps(rubric, indent=0)
        + "\n\nACCOUNT CONTEXT:\n" + _ctx_block(ctx)
        + "\n\nReturn the review JSON."
    )
    return system, user


# --- Targeted intervention planning -----------------------------------------
def intervention(segment_name, member_summaries):
    system = PLAYBOOK + _SEP + (
        "You are a CS strategy lead. A segment of accounts shows declining "
        "outcomes. Design ONE corrective intervention: name the root cause, the "
        "play, the owner, a measurable success metric with a target, and the "
        "measurement window. Respond ONLY with JSON: {segment: str, root_cause: "
        "str, intervention: str, steps: [str], success_metric: str, target: str, "
        "measurement_window_days: int, accounts: [account_id], risk_if_ignored: str}."
    )
    user = (
        "SEGMENT: " + segment_name + "\nMEMBERS:\n"
        + json.dumps(member_summaries, indent=0)
        + "\n\nReturn the intervention plan JSON."
    )
    return system, user


# --- 24/7 escalation reasoning ----------------------------------------------
def escalation(trigger, ctx):
    system = PLAYBOOK + _SEP + (
        "You are the on-call senior CSM handling an escalation 24/7. Produce a "
        "decisive escalation package: severity, who to page, immediate actions, "
        "exec-comms line, and renewal/expansion impact. Respond ONLY with JSON: "
        "{severity: P1|P2|P3, page: [str], immediate_actions: [str], "
        "exec_comms: str, blast_radius: str, eta_hours: int, "
        "revenue_at_risk: int}."
    )
    user = (
        "ESCALATION TRIGGER: " + trigger
        + "\n\nACCOUNT CONTEXT:\n" + _ctx_block(ctx)
        + "\n\nReturn the escalation package JSON."
    )
    return system, user


# --- Evaluation / QA: LLM-as-judge ------------------------------------------
def judge(stage_name, output_obj, standards):
    rubric = {s["standard_id"]: s["description"] for s in standards}
    system = PLAYBOOK + _SEP + (
        "You are an independent evaluator. Judge whether a workflow stage's "
        "output meets the quality bar. Score 1-5 and flag any failed standard. "
        "Respond ONLY with JSON: {stage: str, score: 1-5, passed: bool, "
        "failed_standards: [standard_id], issues: [str]}."
    )
    user = (
        "STAGE: " + stage_name
        + "\nOUTPUT:\n" + json.dumps(output_obj, indent=0)
        + "\n\nQUALITY STANDARDS:\n" + json.dumps(rubric, indent=0)
        + "\n\nReturn the evaluation JSON."
    )
    return system, user
