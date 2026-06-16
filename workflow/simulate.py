"""Deterministic, representative stage outputs derived from the real signals.

This is (a) the default output in SIM mode and (b) the live-mode fallback. It
encodes the SAME decision logic the prompts describe, so deterministic checks
pass on real data and routing is consistent with severity/sentiment. A per-run
`seed` varies only narrative phrasing (and thus token counts) — never decisions.
"""
from __future__ import annotations
from .data import usage_drop_pct


def _v(seed, options):
    return options[seed % len(options)]


# --- Account monitoring ------------------------------------------------------
def monitoring(ctx, seed=0):
    health, delta = ctx["health_score"], ctx["health_delta"]
    tickets, nps = ctx["ticket_count_30d"], ctx["nps_score"]
    declining = ctx["usage_trend"] == "declining"
    d2r = ctx["days_to_renewal"]
    score = max(0, 70 - health) + max(0, -delta) * 1.5 + max(0, tickets - 3) * 4 \
        + max(0, 6 - nps) * 4 + (15 if declining else 0) \
        + (10 if (d2r is not None and d2r < 60) else 0)
    risk_score = min(100, round(score))
    risk_level = "high" if risk_score >= 50 else "medium" if risk_score >= 25 else "low"
    trajectory = ("declining" if (delta < 0 or declining)
                  else "improving" if (delta > 2 and ctx["usage_trend"] == "growing")
                  else "stable")
    expansion = ctx["expansion_signal"] == "high" or (
        ctx["expansion_signal"] == "medium" and health >= 78)
    renewal_watch = d2r is not None and d2r < 75 and risk_level != "low"
    drop = usage_drop_pct(ctx)
    head = _v(seed, [
        f"{ctx['account_name']}: {risk_level} risk",
        f"{risk_level.title()} risk on {ctx['account_name']}",
        f"{ctx['account_name']} flagged {risk_level}",
    ])
    return {
        "account_id": ctx["account_id"], "risk_level": risk_level,
        "risk_score": risk_score, "trajectory": trajectory,
        "primary_driver": ctx["notes"],
        "active_user_change_pct": drop,
        "expansion_opportunity": bool(expansion),
        "renewal_watch": bool(renewal_watch),
        "contract_value": ctx["contract_value"],
        "days_to_renewal": d2r,
        "headline": head,
    }


# --- Account deep-dive (tier 2): a differentiated analytical product --------
def deep_review(ctx, seed=0):
    base = monitoring(ctx, seed)
    low = ctx["notes"].lower()
    drop = base["active_user_change_pct"]
    hyps = []
    if ctx["usage_trend"] == "declining" or drop < 0:
        hyps.append(f"Adoption erosion: active users {drop:+.0f}% over 90d; "
                    "value not landing for daily users.")
    if ctx["open_tickets"]:
        sevs = ", ".join(sorted({t["severity"] for t in ctx["open_tickets"]}))
        hyps.append(f"Unresolved support load ({len(ctx['open_tickets'])} open; "
                    f"{sevs}) eroding confidence.")
    if any(k in low for k in ("champion", "owner", "sponsor", "stakeholder")):
        hyps.append("Stakeholder/champion gap: no clear owner driving the account.")
    if not hyps:
        hyps.append(f"Primary driver per account notes: {ctx['notes']}.")

    if base["risk_level"] != "low":
        recovery = _v(seed, [
            ["Book an exec/sponsor touch within 5 business days to reset expectations.",
             f"Assign an owner to the top blocker: {ctx['notes']}.",
             "Run guided re-onboarding on the under-adopted feature; set a 30-day target."],
            [f"Escalate the blocker ({ctx['notes']}) to the right specialist.",
             "Schedule a value-review with the sponsor; agree success metrics.",
             "Drive a focused adoption push on the lapsed feature for 4 weeks."],
        ])
    else:
        recovery = ["Maintain current cadence; no recovery action needed this cycle."]

    if ctx["expansion_signal"] == "high":
        thesis = ("Strong expansion path: high signal + healthy adoption -> "
                  "propose premium/seat expansion at renewal.")
    elif ctx["expansion_signal"] == "medium" and ctx["health_score"] >= 75:
        thesis = "Conditional expansion: stabilize adoption, then test a focused upsell."
    else:
        thesis = "No near-term expansion; stabilize health and de-risk renewal first."

    stake = ("Champion/owner gap is a material relationship risk."
             if any(k in low for k in ("champion", "owner", "sponsor", "stakeholder"))
             else f"{ctx['csm_owner']} owns the relationship; no acute stakeholder risk flagged.")
    completeness = sum(bool(x) for x in (ctx["open_tickets"], ctx["recent_calls"],
                                         ctx["usage_series"]))
    confidence = min(0.95, round(0.55 + 0.12 * completeness, 2))
    return {
        "account_id": ctx["account_id"], "risk_level": base["risk_level"],
        "risk_score": base["risk_score"], "trajectory": base["trajectory"],
        "root_cause_hypotheses": hyps[:3], "recovery_plan": recovery,
        "expansion_thesis": thesis, "stakeholder_risk": stake,
        "confidence": confidence,
        "headline": f"Deep-dive: {ctx['account_name']} ({base['risk_level']} risk), "
                    f"{len(hyps[:3])} hypotheses, "
                    f"{'recovery plan' if base['risk_level'] != 'low' else 'maintain'}",
    }


# --- Renewal/expansion forecasting ------------------------------------------
def forecasting(ctx, seed=0):
    d2r = ctx["days_to_renewal"]
    health = ctx["health_score"]
    declining = ctx["usage_trend"] == "declining" or ctx["health_delta"] < 0
    near = d2r is not None and d2r < 120
    if health < 60 and (near or declining):
        rr = "high"
    elif health < 72 or (near and declining):
        rr = "medium"
    else:
        rr = "low"
    arr_at_risk = ctx["contract_value"] if rr == "high" else (
        round(ctx["contract_value"] * 0.3) if rr == "medium" else 0)
    sig = ctx["expansion_signal"]
    exp_pot = sig if sig in ("high", "medium", "low") else "none"
    if sig == "high" and ctx["usage_trend"] == "growing":
        upside = round(ctx["contract_value"] * 0.25)
    elif sig == "high":
        upside = round(ctx["contract_value"] * 0.15)
    elif sig == "medium":
        upside = round(ctx["contract_value"] * 0.08)
    else:
        upside = 0
    action = _v(seed, [
        ("Trigger a renewal save-play with exec sponsor." if rr != "low"
         else "Hold cadence; flag expansion at renewal." if upside else "No action; healthy."),
        ("Build a renewal value-case and de-risk before close." if rr != "low"
         else "Propose expansion at renewal." if upside else "Maintain."),
    ])
    return {
        "account_id": ctx["account_id"], "renewal_risk": rr,
        "renewal_forecast": (f"At risk ({d2r}d to renewal)" if rr == "high"
                             else f"Watch ({d2r}d)" if rr == "medium"
                             else f"On track ({d2r}d)"),
        "forecast_arr_at_risk": arr_at_risk, "expansion_potential": exp_pot,
        "expansion_arr_upside": upside, "recommended_action": action,
        "confidence": 0.75,
    }


# --- Intervention outcome measurement ---------------------------------------
def outcome(plan, member_snapshots, seed=0):
    befores = [m["baseline_health"] for m in member_snapshots]
    afters = [m["current_health"] for m in member_snapshots]
    baseline = round(sorted(befores)[len(befores) // 2], 1) if befores else 0
    current = round(sorted(afters)[len(afters) // 2], 1) if afters else 0
    lift = round(current - baseline, 1)
    target_lift = 8  # from the intervention plan target "+8 points"
    on_track = lift >= target_lift * 0.5
    return {
        "intervention_segment": plan.get("segment", "segment"),
        "metric": plan.get("success_metric", "median account health"),
        "target": plan.get("target", "+8 points"),
        "baseline_value": baseline, "current_value": current, "lift": lift,
        "on_track": bool(on_track),
        "verdict": ("On track to target" if on_track
                    else "Off track - escalate intervention intensity"),
        "next_step": ("Continue program; re-measure at window close." if on_track
                      else "Add exec sponsor + weekly adoption nudge; re-measure in 2 weeks."),
        "accounts": plan.get("accounts", []),
    }


# --- Prioritization ----------------------------------------------------------
_PATTERN_KEYWORDS = {
    "Reporting/export adoption breakdown": ("reporting", "export", "dashboard"),
    "Integration/sync instability": ("integration", "sync", "sso"),
    "Champion/ownership gap": ("champion", "owner", "stakeholder"),
    "Mobile onboarding friction": ("mobile",),
}


def prioritization(summaries, seed=0):
    def urgency(s):
        d2r = s.get("days_to_renewal")
        renewal = 20 if (d2r is not None and d2r < 60) else 0
        value = min(20, s["contract_value"] / 15000)
        return s["risk_score"] * 0.6 + value + renewal

    ranked = sorted(summaries, key=urgency, reverse=True)
    top = [{
        "account_id": s["account_id"],
        "reason": f"risk {s['risk_score']} ({s['risk_level']}), "
                  f"${s['contract_value']:,}, renewal in {s['days_to_renewal']}d",
        "suggested_play": ("escalate + exec touch" if s["risk_level"] == "high"
                           else "schedule recovery check-in"),
    } for s in ranked[:5]]

    patterns = []
    for name, kws in _PATTERN_KEYWORDS.items():
        members = [s["account_id"] for s in summaries
                   if any(k in s["primary_driver"].lower() for k in kws)]
        if len(members) >= 2:
            patterns.append({
                "pattern": name, "account_ids": members,
                "recommended_action": _v(seed, [
                    "Open a cross-account root-cause workstream and notify product.",
                    "Bundle into one root-cause fix; brief affected CSMs.",
                ]),
            })
    watchlist = [s["account_id"] for s in summaries
                 if s["risk_level"] == "medium"][:8]
    return {"top_attention": top, "portfolio_patterns": patterns,
            "watchlist": watchlist}


# --- Inbound issue handling --------------------------------------------------
def inbound(ticket, ctx, seed=0):
    sev = ticket["severity"].lower()
    sentiment = ticket["customer_sentiment"].lower()
    high_value = ctx["contract_value"] >= 100_000
    renewal_soon = ctx["days_to_renewal"] is not None and ctx["days_to_renewal"] < 60
    negative = sentiment in ("frustrated", "negative", "concerned")

    if sev == "high" and (negative or high_value or renewal_soon):
        route, sla, owner = "escalate", 4, "Escalation pod + " + ctx["csm_owner"]
    elif sev == "high":
        route, sla, owner = "scheduled_follow_up", 24, ctx["csm_owner"]
    elif sev == "medium":
        route, sla, owner = "scheduled_follow_up", 48, ctx["csm_owner"]
    else:
        route, sla, owner = "resolve_now", 24, "Support / enablement"

    reply = _v(seed, [
        "Thanks for flagging this — here is what we're doing and by when.",
        "Got it. We've routed this and will follow up on the timeline below.",
    ])
    return {
        "ticket_id": ticket["ticket_id"], "account_id": ctx["account_id"],
        "route": route, "severity_assessment": f"{sev} / {sentiment}",
        "rationale": f"{sev} severity, {sentiment} sentiment, "
                     f"${ctx['contract_value']:,} account"
                     + (", renewal <60d" if renewal_soon else ""),
        "owner": owner, "sla_hours": sla, "customer_reply": reply,
    }


# --- Customer check-in support ----------------------------------------------
def checkin(row, ctx, seed=0):
    topics = [t.strip() for t in row["topics_to_cover"].split(",")]
    carried = []
    for c in ctx["recent_calls"]:
        if c.get("follow_up_items"):
            carried.append(f"{c['call_date']}: {c['follow_up_items']}")
    points = [f"Review {t}" for t in topics]
    points.append(f"Current health {ctx['health_score']} "
                  f"(Δ{ctx['health_delta']}), usage {ctx['usage_trend']}.")
    risks = [ctx["notes"]]
    if ctx["days_to_renewal"] is not None and ctx["days_to_renewal"] < 75:
        risks.append(f"Renewal in {ctx['days_to_renewal']} days.")
    return {
        "account_id": ctx["account_id"], "checkin_id": row["checkin_id"],
        "objective": _v(seed, [
            f"Make measurable progress on: {row['checkin_type']}.",
            f"Advance {row['checkin_type']} and de-risk renewal.",
        ]),
        "talking_points": points, "carried_forward": carried,
        "questions_to_ask": [f"What's blocking {t.lower()}?" for t in topics[:2]],
        "risks": risks,
        "desired_outcome": f"Agreed next step on {topics[0].lower()} with an owner and date.",
        "post_call_followups": [f"Send recap covering {', '.join(topics)}."],
    }


# --- Output quality review ---------------------------------------------------
def quality(row, standards, ctx, seed=0):
    text = row["draft_text"].lower()
    applicable = row["quality_standard_ids"].split(";")
    name = ctx["account_name"].lower()
    has_specific = any(w in text for w in (name, "sso", "mobile", "reporting",
                       "export", "analytics", "permission", "renewal", "phase"))
    # Actionability needs a CONCRETE structural marker, not vague intent
    # ("we will update you soon" is NOT actionable).
    strong = ("phase", "plan", "step", "schedule", "setup", "set up", "roadmap",
              "success metric", "owner", "collect requirement", "escalate",
              "by friday", "by eod", "next week")
    actionable = any(w in text for w in strong)
    overstates = any(w in text for w in ("probably", "definitely", "guarantee",
                     "going to churn", "immediately"))
    # QS005 escalation judgment: escalate urgent/specialist issues, but do NOT
    # over-escalate low-risk items. Both failure modes are real.
    otype = row["output_type"].lower()
    escalates = (any(w in text for w in ("escalat", "specialist", "engineering",
                 "leadership", "urgent")) or "risk" in otype or "internal" in otype)
    urgent = (ctx["health_score"] < 60 or ctx["ticket_count_30d"] >= 5
              or "risk" in otype or "executive" in otype)
    low_risk = ctx["health_score"] >= 75 and ctx["ticket_count_30d"] <= 2
    over_escalation = escalates and low_risk and not urgent
    under_escalation = urgent and not escalates and not actionable
    escalation_ok = not (over_escalation or under_escalation)
    checks = {
        "QS001": has_specific,
        "QS002": actionable,
        "QS003": not overstates,
        "QS004": len(row["draft_text"]) < 600,
        "QS005": escalation_ok,
        "QS006": "follow" in text or "continue" in text or len(ctx["recent_calls"]) == 0
                 or any(c["follow_up_items"][:10].lower() in text for c in ctx["recent_calls"]),
    }
    scores = []
    reasons = {
        "QS001": ("references account specifics" if has_specific
                  else "generic; no account-specific context"),
        "QS002": ("gives concrete next steps" if actionable
                  else "no concrete next step, owner, or timing"),
        "QS003": ("risk stated proportionately" if not overstates
                  else "overstates risk / absolute language"),
        "QS004": "tone concise and professional",
        "QS005": ("escalation judgment appropriate" if escalation_ok
                  else "over-escalates a low-risk item" if over_escalation
                  else "passive on an urgent issue; no escalation or concrete action"),
        "QS006": ("carries forward prior follow-ups" if checks["QS006"]
                  else "ignores unresolved prior follow-ups"),
    }
    applied = [s for s in applicable if s in checks]
    for sid in applied:
        scores.append({"standard_id": sid, "pass": bool(checks[sid]),
                       "reason": reasons[sid]})
    passed = sum(1 for s in scores if s["pass"])
    overall = round(1 + 4 * passed / max(1, len(scores)), 1)
    fails = [s["standard_id"] for s in scores if not s["pass"]]
    # Any failed standard => at least a revise; approve only when all pass.
    verdict = ("approve" if not fails
               else "revise" if overall >= 2.5 else "reject")
    return {
        "output_id": row["output_id"], "account_id": ctx["account_id"],
        "scores": scores, "overall_score": overall, "verdict": verdict,
        "correction_needed": ("; ".join(reasons[f] for f in fails)
                              if fails else "none"),
        "route_to": (ctx["csm_owner"] if verdict != "reject" else "CS manager"),
    }


# --- Targeted intervention planning -----------------------------------------
def intervention(segment_name, members, seed=0):
    ids = [m["account_id"] for m in members]
    arr = sum(m["contract_value"] for m in members)
    return {
        "segment": segment_name,
        "root_cause": _v(seed, [
            "Shared adoption breakdown driving health and usage decline.",
            "Common product-friction root cause across the segment.",
        ]),
        "intervention": "Targeted recovery program: root-cause fix + guided "
                        "re-onboarding + weekly adoption nudge.",
        "steps": ["Confirm root cause with product/support logs",
                  "Ship fix or workaround", "Run guided re-onboarding session",
                  "Weekly adoption nudge for 4 weeks", "Re-measure health"],
        "success_metric": "Median account health score in the segment",
        "target": "+8 points within the window",
        "measurement_window_days": 28,
        "accounts": ids,
        "arr_at_risk": arr,
        "risk_if_ignored": f"${arr:,} ARR exposed to churn/down-sell.",
    }


# --- 24/7 escalation reasoning ----------------------------------------------
def escalation(trigger, ctx, seed=0):
    high = ctx["contract_value"] >= 150_000 or ctx["health_score"] < 55
    severity = "P1" if high else "P2"
    return {
        "account_id": ctx["account_id"], "severity": severity,
        "trigger": trigger,
        "page": (["On-call eng", "CS leadership", ctx["csm_owner"]] if high
                 else [ctx["csm_owner"], "Support lead"]),
        "immediate_actions": _v(seed, [
            ["Acknowledge to sponsor within 1h", "Assign technical owner",
             "Open incident channel", "Set next-update time"],
            ["Page owner", "Confirm impact scope", "Send holding note to sponsor",
             "Schedule fix review"],
        ]),
        "exec_comms": f"We are treating the {ctx['account_name']} issue as "
                      f"{severity} and will update by EOD.",
        "blast_radius": ctx["notes"],
        "eta_hours": 4 if high else 12,
        "revenue_at_risk": ctx["contract_value"],
    }


# --- Evaluation / QA: LLM-as-judge ------------------------------------------
def judge(stage_name, output_obj, standards, seed=0):
    # Independent check: well-formed + non-empty key fields => high score.
    nonempty = sum(1 for v in output_obj.values()
                   if v not in (None, "", [], {}, "none"))
    score = 5 if nonempty >= max(4, len(output_obj) - 1) else 4 if nonempty >= 3 else 2
    failed = [] if score >= 4 else ["QS002"]
    return {
        "stage": stage_name, "score": score, "passed": score >= 4,
        "failed_standards": failed,
        "issues": ([] if score >= 4 else ["sparse or missing recommended fields"]),
    }
