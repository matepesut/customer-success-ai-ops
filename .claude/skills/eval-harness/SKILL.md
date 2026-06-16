---
name: eval-harness
description: Eval-driven development for the Customer Success workflow stages — build each stage behind a deterministic check plus an LLM-as-judge rubric scored against quality_standards.csv, one vertical slice at a time. Use when building or hardening a workflow stage, adding quality checks, writing evals, or deciding what "good output" means for account monitoring, issue routing, check-in prep, quality review, or interventions.
---

# Eval Harness (eval-driven slices)

Adapted from `tdd`. We are not shipping product code; we are shipping a
*simulation whose outputs are checked*. Each stage is a deep module: small input
(account context), small output (a typed dict), checked two ways.

## Philosophy

Every stage output is validated by **two complementary checks**:

1. **Deterministic checks** (free, fast, always run) — schema/shape, required
   fields present, routing label ∈ allowed set, IDs resolve to real accounts,
   severity/priority within range, no empty recommendations. These are the
   regression backbone.
2. **LLM-as-judge** (sampled, costed) — score the output against the relevant
   `quality_standards.csv` rows (QS001 customer-specific context, QS002
   actionability, QS003 risk accuracy, QS004 tone, QS005 escalation judgment,
   QS006 follow-up continuity). Returns per-standard pass/fail + a 1–5 score +
   one-line rationale. This is the `Output quality review` and `Evaluation / QA`
   stage itself, reused as the project's own test oracle.

## Anti-pattern: horizontal slices

Do **not** stub all nine stages then implement all nine. Build vertically:
one stage → its deterministic check → its judge rubric → a real run on the
synthetic data → confirm green → next stage. Each slice teaches the next.

```
RIGHT (vertical):
  monitoring → check → judge → run on A001..A018 → green
  prioritization → check → run → green
  ...
```

## Per-stage loop

```
[ ] Define the typed output (a dict with explicit keys) for the stage.
[ ] Write the deterministic check first; run it against a hand-made bad output → it FAILS.
[ ] Wire the stage (prompt template + model call via the harness).
[ ] Run on the real synthetic data; deterministic check passes.
[ ] Add the judge rubric (only the QS ids that apply to this stage).
[ ] Record measured input/output tokens for the stage.
```

## What good looks like per stage (the rubric anchors)

- **Account monitoring**: correct risk direction (health delta + usage_trend agree), names the specific driver from notes, renewal proximity flagged when <60 days.
- **Prioritization**: ranking is justified by signals, not vibes; surfaces ≥1 portfolio-level pattern (e.g. "reporting-module adoption drop across A001/A010").
- **Inbound issue handling**: route ∈ {resolve_now, scheduled_follow_up, escalate}; High+frustrated/negative → escalate; Low enablement → resolve_now; route matches severity+sentiment.
- **Check-in support**: brief carries forward `follow_up_items` from call_notes (QS006); covers every `topics_to_cover`.
- **Quality review**: flags the actual weakness (O001 is vague/no plan → fails QS002; O006 overstates churn → fails QS003); routes a correction.
- **Intervention**: targets a real declining segment, states a measurable success metric and a measurement window.

## Reliability / failure handling (must exist)

- Every model call: bounded retries with backoff; on final failure the stage
  returns a typed `error` record, never crashes the run.
- Malformed JSON from the model → one re-ask, then deterministic fallback.
- Unknown account_id / missing CSV row → skip with a logged warning, not a crash.
- The end-to-end run prints a summary: stages run, checks passed/failed,
  escalations raised, tokens + cost per stage.

## Don't refactor while red

Get the slice green (deterministic check passing on real data) before cleaning
up prompts or extracting helpers.
