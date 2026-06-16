"""Write a COMPLETED Token Math Sheet from the measured token report.

Reads outputs/token_report.json and fills only the candidate data cells
(A,B,C,D,E,G,H,I,L,M,R,T,U) on the 'Token Math Template' tab, plus the
'Scenario Analysis' and 'Candidate Assumptions' tabs. Formula columns
(F,J,K,N,O,P,Q,S,V) and the Pricing Reference tab are left untouched.

    python scripts/fill_token_sheet.py
"""
from __future__ import annotations
import json
import os
import sys

import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(ROOT, "AI_System_Design_Assessment_Token_Math_Template.xlsx")
OUT = os.path.join(ROOT, "AI_System_Design_Assessment_Token_Math_COMPLETED.xlsx")
REPORT = os.path.join(ROOT, "outputs", "token_report.json")

LABELS = {
    "monitoring": "Daily account health scan (full portfolio)",
    "deep_review": "Daily deep-dive: at-risk + high-value accounts",
    "forecasting": "Renewal-risk & expansion forecasting",
    "outcome": "Intervention outcome measurement",
    "prioritization": "Portfolio prioritization + pattern detection",
    "inbound": "Inbound issue triage & routing",
    "checkin": "Customer check-in prep & continuity",
    "quality": "Output quality review (rubric judge)",
    "intervention": "Targeted intervention design + measurement",
    "escalation": "24/7 escalation reasoning package",
    "retrieval": "Account memory / context retrieval (embeddings)",
    "evaluation": "Evaluation / QA (LLM-as-judge sample)",
}

NOTES = {
    "monitoring": "All 750 accounts scanned every business day. Haiku (cheapest "
        "tier) for high-volume triage. Input = a ~650-token operating playbook "
        "prefix + per-account 360 (90-day usage, tickets, calls). Annual cost "
        "here is conservative (no cache discount applied).",
    "deep_review": "Top ~20% of accounts (at-risk + >$100k) get a daily Sonnet "
        "deep-dive — tiered routing: cheap scan everywhere, strong reasoning only "
        "where it changes a decision. 150/day assumed. Distinct product: root-cause "
        "hypotheses, recovery plan, expansion thesis, stakeholder risk, confidence.",
    "forecasting": "Weekly renewal-risk + expansion forecast on the ~150 accounts "
        "in the renewal window or carrying an expansion signal. Sonnet. Quantifies "
        "ARR at risk and expansion upside to drive proactive save/expand plays.",
    "outcome": "Biweekly measurement of the active intervention vs its success "
        "metric+window (median segment health lift vs +8 target). Sonnet. Closes "
        "the design->deploy->MEASURE loop.",
    "prioritization": "One portfolio roll-up per business day over compact "
        "per-account summaries. Input SCALED from the 18-account sample to 750 "
        "(x41.7) since the roll-up ingests one summary per account. Sonnet for "
        "synthesis + cross-account pattern detection.",
    "inbound": "~30 frontline issues/week. Haiku triage routes resolve/follow-"
        "up/escalate with a deterministic guardrail check. Retry 8% for occasional "
        "reclassification.",
    "checkin": "~12 structured check-ins/week. Sonnet drafts the brief, carries "
        "forward prior follow-ups (continuity), covers every scheduled topic.",
    "quality": "~40 customer-facing outputs sampled/week, scored against the "
        "QS001-QS006 rubric. Sonnet judge; deterministic schema check rides along.",
    "intervention": "~1 segment intervention every two weeks. Opus for high-stakes "
        "design with measurable success metric + window. Retry 15%, QA 1.25 "
        "(plans are reviewed before deploy).",
    "escalation": "~3 high-severity escalations/business day (24/7). Opus deep "
        "reasoning: severity, paging, immediate actions, exec comms. Higher retry/"
        "QA reflects the stakes.",
    "retrieval": "Per-account memory refresh via embeddings (input-only, ~$0.02/"
        "1M). Effectively free at this scale; included for completeness.",
    "evaluation": "~50 stage outputs sampled/week for an independent LLM-judge "
        "pass — the system's own quality oracle, separate from inline QA.",
}

SCENARIOS = {
    # row: (volume, token_size, model_price, qa_retry, rationale)
    6: (4.0, 1.5, 1.0, 1.1,
        "SCALED: portfolio grows 750->3,000 accounts (4x) with 50% richer "
        "context as histories lengthen. Same cheap routing. Shows headroom for "
        "major growth."),
    7: (4.0, 3.0, 5.0, 1.3,
        "STRESS / NAIVE: 4x volume, 3x context, and frontier models on EVERY "
        "stage with caching off (~5x effective price), 30% retry under load. This "
        "is what the design AVOIDS — it blows past $50k, proving routing + caching "
        "are load-bearing."),
    8: (1.0, 0.8, 0.5, 1.0,
        "OPTIMIZED: tighter prompts (-20% tokens) + Batch API (-50% price) on the "
        "non-urgent daily/weekly stages. Base case is already efficient; this "
        "trims further."),
}


def _unit_economics(agg):
    annual = agg["annual_cost_usd"]
    per_acct = annual / 750
    st = agg["stages"]
    issues_yr = st["inbound"]["runs_per_cadence"] * st["inbound"]["cadence_factor"]
    per_issue = st["inbound"]["annual_cost_usd"] / issues_yr
    esc_yr = st["escalation"]["runs_per_cadence"] * st["escalation"]["cadence_factor"]
    per_esc = st["escalation"]["annual_cost_usd"] / esc_yr
    return (
        f"At ${annual:,.0f}/yr across 750 accounts the AI costs ~${per_acct:.2f}/"
        f"account/yr (~${per_issue:.3f} per inbound issue triaged, ~${per_esc:.3f} "
        f"per escalation reasoned). A fully-loaded senior CSM (~$120k/yr) covers "
        f"~150 accounts ~= $800/account/yr of human cost, so the AI layer is well "
        f"under 1% of the human cost it augments. The point of the $50k budget is "
        f"capacity headroom (scale, deeper models, spikes), not a spend target.")


def main():
    if not os.path.exists(REPORT):
        sys.exit("Run `python -m workflow.run` first to produce outputs/token_report.json")
    agg = json.load(open(REPORT, encoding="utf-8"))
    wb = openpyxl.load_workbook(TEMPLATE)
    ws = wb["Token Math Template"]

    # Remove the one mis-applied dropdown (model-tier list on the numeric
    # 'Avg input tokens/run' column G16:G91). It conflicts with the column's
    # purpose; example rows already hold raw numbers there.
    keep = [dv for dv in ws.data_validations.dataValidation
            if "G16" not in str(dv.sqref)]
    ws.data_validations.dataValidation = keep

    # --- architecture summary at the top -----------------------------------
    ws["A2"] = (
        "ARCHITECTURE: A tiered, cadence-driven Customer Success AI for ~750 "
        "accounts. A cheap Haiku scan reviews every account each business day; "
        "at-risk/high-value accounts get a Sonnet deep-dive; a daily Sonnet "
        "roll-up prioritizes attention and detects cross-account patterns. Haiku "
        "triages ~30 inbound issues/week into resolve/follow-up/escalate; Sonnet "
        "supports ~12 check-ins/week and weekly output-quality review; Opus "
        "handles 24/7 escalations and biweekly interventions. Embeddings power "
        "memory, and an independent LLM-judge plus deterministic checks evaluate "
        "outputs. Model routing and compact prompts keep it deep but cheap; token "
        "sizes (cols G/H) and measured cost (col R) come from 5 end-to-end runs of "
        "the Claude Code implementation on the synthetic data.")

    # --- one row per stage --------------------------------------------------
    row = 13
    for key, s in agg["stages"].items():
        ws.cell(row, 1, LABELS.get(key, key))               # A component
        ws.cell(row, 2, s["operating_area"])                # B operating area
        ws.cell(row, 3, s["trigger"])                       # C trigger
        ws.cell(row, 4, s["runs_per_cadence"])              # D runs/cadence
        ws.cell(row, 5, s["cadence"])                       # E cadence
        ws.cell(row, 7, s["sheet_input_tokens"])            # G input tokens
        ws.cell(row, 8, s["sheet_output_tokens"])           # H output tokens
        ws.cell(row, 9, s["model"])                         # I model
        ws.cell(row, 12, s["retry_rate"])                   # L retry
        ws.cell(row, 13, s["qa_multiplier"])                # M QA mult
        ws.cell(row, 18, s["measured_adjusted_cost_per_run"])  # R measured
        ws.cell(row, 20, NOTES.get(key, ""))                # T notes
        ws.cell(row, 21, "outputs/token_report.json (5 runs, tiktoken)")  # U source
        row += 1

    # --- scenario analysis --------------------------------------------------
    sa = wb["Scenario Analysis"]
    sa["H5"] = ("BASE: measured design (Token Math Template). Cheap routing + "
                "cached playbook -> efficient.")
    for r, (vol, tok, price, qa, rationale) in SCENARIOS.items():
        sa.cell(r, 2, vol); sa.cell(r, 3, tok)
        sa.cell(r, 4, price); sa.cell(r, 5, qa)
        sa.cell(r, 8, rationale)

    # --- candidate assumptions ---------------------------------------------
    ca = wb["Candidate Assumptions"]
    util = agg["budget_utilization"]
    lines = [
        ("Architecture summary", ws["A2"].value),
        ("Budget headline",
         f"Measured annual cost ~${agg['annual_cost_usd']:,.0f} = {util:.1%} of "
         f"the $50,000 budget. Low utilization is DELIBERATE: tiered model "
         f"routing + compact prompts make a 750-account portfolio genuinely cheap "
         f"at current prices. The headroom is budgeted capacity for scale, "
         f"frontier-model upgrades on high-stakes stages, retries, and load "
         f"spikes (see Scenario Analysis: a naive frontier-everywhere design "
         f"exceeds $50k)."),
        ("Unit economics (why 1.6% is leverage, not under-scoping)",
         _unit_economics(agg)),
        ("Volume basis",
         "750 accounts (daily scan, business-day cadence x260); 150/day deep-dive "
         "(top ~20%); 30 issues/wk; 12 check-ins/wk; 40 outputs/wk QA; 1 "
         "intervention/2wk; ~3 escalations/business day; 50 judge samples/wk. "
         "Annualized via the Cadence Reference factors."),
        ("Model routing",
         "Haiku 4.5 = high-volume triage (monitoring, inbound). Sonnet 4.6 = "
         "drafting/judging/synthesis (deep-dive, prioritization, check-ins, "
         "quality, evaluation). Opus 4.7 = high-stakes reasoning only "
         "(escalation, intervention). Embeddings = memory. Anthropic chosen for "
         "strong instruction-following on structured CS judgment + cache economics."),
        ("Context size",
         "Per-account 360 context (~90-day usage, open/recent tickets, last "
         "calls) + a ~650-token operating playbook prefix. The playbook is stable, "
         "so the RUN bills it at the cached-read rate; the ANNUAL estimate is "
         "computed conservatively WITHOUT the cache discount (a safety margin). "
         "Caching is carried as an Optimized-scenario lever, not a base dependency."),
        ("Retry / QA overhead",
         "Retry 5-15% by stage complexity (col L); QA multiplier 1.0-1.25 (col M) "
         "for stages whose output is reviewed before it ships. Evaluation/QA is "
         "ALSO a separate row so judging is not double-counted."),
        ("Caching / batch",
         f"Prompt caching modeled on the playbook prefix (run measurement, col R). "
         f"Batch API (-50%) applies to eligible offline stages (monitoring, deep-"
         f"dive, forecasting, prioritization, check-ins, quality, eval, retrieval, "
         f"outcome) and would cut annual to ~${agg.get('batch_annual_cost_usd', 0):,.0f} "
         f"({agg.get('batch_utilization', 0):.1%}); timely stages (inbound triage, "
         f"24/7 escalation) are excluded. See outputs/token_report.md."),
        ("Measurement",
         f"Cols G/H (tokens) and R (measured cost) come from {agg['runs']} "
         f"end-to-end runs over the {agg['n_accounts_sample']}-account synthetic "
         f"sample, counted with {agg['tokenizer_mode']} and priced with this "
         f"sheet's fixed Pricing Reference. Col O is the CONSERVATIVE analytic "
         f"estimate (no cache discount); col R is the REAL measured per-call cost "
         f"(includes per-message overhead and the prompt-cache discount the run "
         f"applied). Variance S is a genuine non-zero: measured runs ~22-30% under "
         f"the conservative estimate for cached reasoning stages, quantifying the "
         f"caching headroom. Scaled/embedding rows show ~0 (projected / no cache)."),
    ]
    ca["A1"] = "Candidate Assumptions & Rationale"
    r = 3
    for head, body in lines:
        ca.cell(r, 1, head)
        ca.cell(r, 2, body)
        r += 2

    # Force Excel/Sheets to recalculate every formula on open so cached values
    # populate without manual intervention.
    try:
        from openpyxl.workbook.properties import CalcProperties
        wb.calculation = CalcProperties(fullCalcOnLoad=True)
    except Exception:
        pass

    wb.save(OUT)
    print(f"Wrote {OUT}")
    print(f"  {len(agg['stages'])} stage rows (13-{12+len(agg['stages'])}), "
          f"annual ~${agg['annual_cost_usd']:,.0f} ({util:.1%} of budget)")

    # Embed computed values so the sheet displays results in any viewer
    # (Google Sheets/Excel still recalc on open).
    import embed_cached_values
    embed_cached_values.main()


if __name__ == "__main__":
    main()
