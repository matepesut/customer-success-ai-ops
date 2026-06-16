# Customer Success AI Operations — Workflow Simulation

An end-to-end, runnable simulation of an AI system that performs core
**Customer Success** operational work for a B2B SaaS portfolio of **~750
accounts** against a fixed **$50,000/year token budget**.

It demonstrates the full operating scope — account review → prioritization →
inbound issue handling → check-in support → output quality review → targeted
intervention → 24/7 escalation — with deterministic + LLM-judge quality checks
and **measured token/cost accounting per stage**.

> Submission map: **B** = this project · **A** = `AI_System_Design_Assessment_Token_Math_COMPLETED.xlsx` (generated from measured runs) · **C** = `session_log.md`.

## Quick start

```bash
pip install -r requirements.txt          # tiktoken (anthropic/openpyxl/python-docx optional)
python -m workflow.run                    # 5 end-to-end runs on the synthetic data
python -m pytest -q                       # eval / quality-check suite (8 tests)
python scripts/run_evals.py               # score routing/verdicts vs a golden labeled set
python scripts/fill_token_sheet.py        # write Submission A (fills + embeds cached values)
python scripts/fill_build_memo.py         # write Submission C (AI Build Process Memo)
python scripts/verify_deliverables.py     # trace every formula + cross-artifact congruence
```

`verify_deliverables.py` re-implements every Token Math Sheet formula from the
workbook's own Pricing/Cadence tabs, confirms each calculated cell equals its
expected value (B4 matches the measured report, all 7 areas Covered, no review
flags, and column S shows the real measured-vs-conservative-estimate variance),
and checks that the sheet, the measured run report, and the memo all agree.

No API key required. The harness runs in **simulated mode** by default and still
produces real token counts (see *Measurement* below). Outputs land in `outputs/`.

## What one run does (12 stages)

| # | Stage | Operating area | Model tier | Cadence |
|---|-------|----------------|-----------|---------|
| 1 | Memory / context retrieval | `Memory / context retrieval` | embeddings | per run |
| 2 | Account monitoring (daily scan) | `Account monitoring` | Haiku 4.5 | business day ×750 |
| 2b| Deep-dive (root-cause, recovery plan, expansion thesis) | `Account monitoring` | Sonnet 4.6 | business day ×150 |
| 2c| Renewal-risk & expansion forecasting | `Account monitoring` | Sonnet 4.6 | weekly ×150 |
| 3 | Prioritization + pattern detection | `Prioritization` | Sonnet 4.6 | business day |
| 4 | Inbound issue triage & routing | `Inbound issue handling` | Haiku 4.5 | 30/wk |
| 5 | Check-in prep & continuity | `Customer check-in support` | Sonnet 4.6 | 12/wk |
| 6 | Output quality review (rubric) | `Output quality review` | Sonnet 4.6 | 40/wk |
| 7 | Targeted intervention design | `Targeted intervention planning` | Opus 4.7 | biweekly |
| 7b| Intervention **outcome measurement** | `Targeted intervention planning` | Sonnet 4.6 | biweekly |
| 8 | 24/7 escalation reasoning | `24/7 responsiveness / escalation` | Opus 4.7 | event-driven |
| 9 | Evaluation / QA (LLM-as-judge) | `Evaluation / QA` | Sonnet 4.6 | sampled |

**Routing for resolution / follow-up / escalation** happens in stage 4: every
ticket is classified into `resolve_now` / `scheduled_follow_up` / `escalate`,
and escalations flow into stage 8. The operating-area labels match the Token
Math Sheet's coverage check exactly.

## Architecture & cost discipline

- **Tiered model routing** — cheap **Haiku** for high-volume triage; **Sonnet**
  for drafting/judging/synthesis; **Opus** only for high-stakes escalation and
  intervention design. Embeddings for memory.
- **Compact prompts + caching lever** — base-case affordability comes from cheap
  Haiku routing and compact (~650-token) prompts. A stable operating playbook
  (policy + rubric + worked example) is prepended to every reasoning call; the
  run measurement bills it at the cached-read rate, while the **annual estimate
  is computed conservatively without the cache discount** and caching is carried
  as an Optimized-scenario lever (so the headline number is a safe upper bound).
- **Reliability** — bounded retries with backoff, JSON-parse fallback to a
  deterministic result, unknown-account skips, and typed metering so a bad call
  never crashes a run. Live mode degrades to simulated on API failure.

## Evaluation / quality checks

Three layers:

1. **Deterministic checks** (`workflow/checks.py`) — schema, allowed values,
   referential integrity, and **routing guardrails** (e.g. High+frustrated must
   escalate; Low severity must not). The regression backbone (`tests/test_checks.py`,
   20 tests).
2. **LLM-as-judge** (stage 9) — scores sampled outputs against the
   `quality_standards.csv` rubric (QS001–QS006). The same rubric powers the
   weekly output-quality review (stage 6), which correctly flags vague drafts
   (O001/O002 → revise), generic ones (O003/O004 → reject), and an overstated-
   risk note (O006 → QS003 fail).
3. **Golden eval set** (`evals/golden_labels.csv` + `scripts/run_evals.py`) —
   measures routing/verdict accuracy and macro precision/recall against human
   ground-truth labels (~92% routing, ~88% verdicts) and **surfaces the real
   disagreements** between the heuristic and a human (T003, O007).

**Regression gate:** `python -m workflow.run` itself exits non-zero if any
deterministic check fails or the judge pass-rate drops below baseline — so the
end-to-end run is the gate, not just pytest. `run_evals.py` is a second offline
gate on label accuracy.

## Measurement (how token/cost numbers are produced)

- **Simulated mode (default)** — a real BPE tokenizer (`tiktoken cl100k_base`)
  counts the *actual assembled prompt* (system + cached playbook + user) and a
  representative scripted output. Input-token counts are genuine; only the
  output text is templated. Deterministic and reproducible.
- **Live mode** — set `ANTHROPIC_API_KEY` and the harness calls the real API,
  reading `usage.input_tokens` / `usage.output_tokens` from each response. Same
  accounting path; same pricing.

Either way cost is computed from the **fixed Token Math Sheet pricing**, so the
implementation's measured cost (sheet column R) is directly comparable to the
estimate (column O). See `outputs/token_report.md`.

## Measured results (5 runs, simulated mode)

- Avg cost per end-to-end run (18-account sample, all stages): **~$0.30**
- Projected **annual cost ≈ $935** (conservative, no-cache estimate) = **~1.9%**
  of the $50,000 budget; measured per-call cost runs ~22–30% under this (column S).
- **Batch-API option**: ~**$476** (0.9%) — eligible offline stages at −50%
  (excludes inbound triage + 24/7 escalation).
- Low utilization is **deliberate**: tiered routing + caching make a
  750-account portfolio genuinely cheap at current prices. The headroom is
  budgeted capacity for scale, frontier-model upgrades, retries, and spikes — a
  *naive* frontier-everywhere design exceeds the budget (Scenario Analysis →
  Stress = 126%).

## Layout

```
workflow/
  config.py       # paths, fixed pricing, model routing, cadence scaling
  data.py         # load synthetic CSVs; assemble per-account 360 context
  llm.py          # dual-mode client + tiktoken counting + cost
  prompts.py      # actual prompt templates + cached operating playbook
  simulate.py     # deterministic representative outputs (= live fallback)
  checks.py       # deterministic eval/quality checks (routing guardrails)
  stages.py       # 12-stage orchestration + token meter + regression gate
  report.py       # aggregate measured tokens, annualize to 750, batch projection
  run.py          # entry point (python -m workflow.run) + regression gate
scripts/fill_token_sheet.py   # write + embed the completed Token Math xlsx
scripts/fill_build_memo.py    # write Submission C (AI Build Process Memo)
scripts/run_evals.py          # golden-label eval harness (precision/recall)
scripts/verify_deliverables.py# trace every formula + cross-artifact congruence
evals/golden_labels.csv       # human ground-truth labels for routing/verdicts
tests/test_checks.py          # eval regression suite (20 tests)
outputs/          # saved run outputs + token_report.{json,md}
synthetic_data_central/       # provided dataset (input)
.claude/skills/   # task-specific skills adapted for this build
```
