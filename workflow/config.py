"""Central configuration: paths, fixed pricing, model routing, cadence scaling.

Pricing values are copied verbatim from the assessment Token Math Sheet
(Pricing Reference tab, effective 2026-05-17). DO NOT change them — the sheet
prices the same way, so measured cost (column R) and estimated cost (column O)
stay comparable.
"""
from __future__ import annotations
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "synthetic_data_central")
OUTPUT_DIR = os.path.join(ROOT, "outputs")

PORTFOLIO_SIZE = 750  # accounts the production system is responsible for

# --- Fixed pricing: USD per 1,000,000 tokens (input, output) ---------------
PRICING = {
    "Claude Opus 4.7":          (5.0, 25.0),
    "Claude Sonnet 4.6":        (3.0, 15.0),
    "Claude Haiku 4.5":         (1.0, 5.0),
    "GPT-5.5":                  (5.0, 30.0),
    "GPT-5.4":                  (2.5, 15.0),
    "GPT-5.4 mini":             (0.75, 4.5),
    "text-embedding-3-small":   (0.02, 0.0),
    "text-embedding-3-large":   (0.13, 0.0),
}
# 10% cached-input read rate for Claude (per the sheet's note); cache WRITES are
# billed at 1.25x base input (live mode only).
CACHE_READ_FACTOR = 0.10
CACHE_WRITE_FACTOR = 1.25

# Closest live API model ids (used only when ANTHROPIC_API_KEY is set).
API_MODEL = {
    "Claude Opus 4.7":   "claude-opus-4-8",
    "Claude Sonnet 4.6": "claude-sonnet-4-6",
    "Claude Haiku 4.5":  "claude-haiku-4-5",
}

# --- Stage definitions -------------------------------------------------------
# operating_area MUST match the Token Math Sheet coverage-check strings exactly.
STAGES = {
    "monitoring": {
        "operating_area": "Account monitoring",
        "model": "Claude Haiku 4.5",
        "trigger": "Business-day per-account health scan",
        "cadence": "Business day",
        "runs_per_cadence": PORTFOLIO_SIZE,          # all 750 daily
        "retry": 0.05, "qa_mult": 1.0,
        "scale_input_to_portfolio": False,
    },
    "deep_review": {
        "operating_area": "Account monitoring",
        "model": "Claude Sonnet 4.6",
        "trigger": "Daily strategic deep-dive on at-risk + high-value accounts",
        "cadence": "Business day",
        "runs_per_cadence": 150,                      # top ~20% needing real reasoning
        "retry": 0.08, "qa_mult": 1.1,
        "scale_input_to_portfolio": False,
    },
    "forecasting": {
        "operating_area": "Account monitoring",
        "model": "Claude Sonnet 4.6",
        "trigger": "Weekly renewal-risk + expansion forecast on renewal-window / signal accounts",
        "cadence": "Weekly",
        "runs_per_cadence": 150,                      # accounts in renewal window or w/ signal
        "retry": 0.08, "qa_mult": 1.1,
        "scale_input_to_portfolio": False,
    },
    "prioritization": {
        "operating_area": "Prioritization",
        "model": "Claude Sonnet 4.6",
        "trigger": "Business-day portfolio roll-up + pattern detection",
        "cadence": "Business day",
        "runs_per_cadence": 1,                        # one roll-up/day
        "retry": 0.05, "qa_mult": 1.1,
        "scale_input_to_portfolio": True,            # consumes all 750 summaries
    },
    "inbound": {
        "operating_area": "Inbound issue handling",
        "model": "Claude Haiku 4.5",
        "trigger": "Frontline ticket arrives (route: resolve/follow-up/escalate)",
        "cadence": "Weekly",
        "runs_per_cadence": 30,                       # ~30 issues/week
        "retry": 0.08, "qa_mult": 1.0,
        "scale_input_to_portfolio": False,
    },
    "checkin": {
        "operating_area": "Customer check-in support",
        "model": "Claude Sonnet 4.6",
        "trigger": "Scheduled check-in prep brief + continuity",
        "cadence": "Weekly",
        "runs_per_cadence": 12,                       # ~12 check-ins/week
        "retry": 0.08, "qa_mult": 1.1,
        "scale_input_to_portfolio": False,
    },
    "quality": {
        "operating_area": "Output quality review",
        "model": "Claude Sonnet 4.6",
        "trigger": "Weekly review of customer-facing / account outputs vs rubric",
        "cadence": "Weekly",
        "runs_per_cadence": 40,                       # sampled outputs/week
        "retry": 0.05, "qa_mult": 1.0,
        "scale_input_to_portfolio": False,
    },
    "intervention": {
        "operating_area": "Targeted intervention planning",
        "model": "Claude Opus 4.7",
        "trigger": "Declining segment detected -> design + measure corrective action",
        "cadence": "Biweekly",
        "runs_per_cadence": 1,                        # ~every two weeks
        "retry": 0.15, "qa_mult": 1.25,
        "scale_input_to_portfolio": False,
    },
    "outcome": {
        "operating_area": "Targeted intervention planning",
        "model": "Claude Sonnet 4.6",
        "trigger": "Biweekly measurement of the active intervention vs its success metric",
        "cadence": "Biweekly",
        "runs_per_cadence": 1,
        "retry": 0.05, "qa_mult": 1.0,
        "scale_input_to_portfolio": False,
    },
    "escalation": {
        "operating_area": "24/7 responsiveness / escalation",
        "model": "Claude Opus 4.7",
        "trigger": "High-severity event -> deep reasoning + escalation package",
        "cadence": "Business day",
        "runs_per_cadence": 3,                        # ~3 escalations/business day
        "retry": 0.15, "qa_mult": 1.25,
        "scale_input_to_portfolio": False,
    },
    "retrieval": {
        "operating_area": "Memory / context retrieval",
        "model": "text-embedding-3-small",
        "trigger": "Embed/refresh per-account memory for context assembly",
        "cadence": "Business day",
        "runs_per_cadence": PORTFOLIO_SIZE + 15,      # accounts + active-context refreshes
        "retry": 0.0, "qa_mult": 1.0,
        "scale_input_to_portfolio": False,
    },
    "evaluation": {
        "operating_area": "Evaluation / QA",
        "model": "Claude Sonnet 4.6",
        "trigger": "LLM-as-judge over a sample of stage outputs vs quality standards",
        "cadence": "Weekly",
        "runs_per_cadence": 50,                       # sampled judgments/week
        "retry": 0.05, "qa_mult": 1.0,
        "scale_input_to_portfolio": False,
    },
}

CADENCE_FACTOR = {
    "Business day": 260, "Calendar day": 365, "Weekly": 52,
    "Biweekly": 26, "Monthly": 12, "Quarterly": 4, "Annual": 1,
}

ANNUAL_BUDGET_USD = 50_000

# Batch-API option: non-interactive, scheduled stages can run on the 50%-cheaper
# Batch API. Interactive/timely stages (inbound triage, 24/7 escalation) cannot.
BATCH_DISCOUNT = 0.50
BATCH_ELIGIBLE = {"monitoring", "deep_review", "forecasting", "prioritization",
                  "checkin", "quality", "evaluation", "retrieval", "outcome"}

ROUTE_LABELS = ("resolve_now", "scheduled_follow_up", "escalate")

# Regression gate: an end-to-end run fails (non-zero exit) if any deterministic
# check fails, or the independent LLM-judge pass-rate on our stage outputs drops
# below this baseline. This makes `python -m workflow.run` itself the quality gate.
GATE_MIN_JUDGE_PASS_RATE = 0.8
