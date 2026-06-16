---
name: token-budget
description: Cost-discipline rules for the Customer Success AI system and the assessment Token Math Sheet — fixed prices, tiered model routing, cadence-aware annualization to 750 accounts, retry/QA multipliers, caching/batch assumptions, and mapping measured run tokens into the sheet's pricing so estimate-vs-measured is honest. Use when filling the token math, choosing a model for a stage, sizing tokens per run, or justifying budget utilization.
---

# Token Budget Discipline

The math must be defensible **cell by cell**, not just plausible in total.
Fixed budget: **$50,000/year**. Goal is a realistic design, not spending the
whole budget — under-utilization is fine if explained.

## Fixed pricing (USD per 1M tokens — DO NOT alter these in the sheet)

| Model | in | out | cached in |
|-------|----|-----|-----------|
| GPT-5.5 | 5.0 | 30.0 | 0.5 |
| GPT-5.4 | 2.5 | 15.0 | 0.25 |
| GPT-5.4 mini | 0.75 | 4.5 | 0.075 |
| text-embedding-3-small | 0.02 | 0 | 0 |
| text-embedding-3-large | 0.13 | 0 | 0 |
| Claude Opus 4.7 | 5.0 | 25.0 | 0.5 |
| Claude Sonnet 4.6 | 3.0 | 15.0 | 0.3 |
| Claude Haiku 4.5 | 1.0 | 5.0 | 0.1 |

Column I (Model) must use one of these exact strings — J/K are array-formula
lookups against the Pricing Reference tab. A typo silently breaks the cost.

## Routing rule

Cheap model for high-volume/simple; strong model only where reasoning earns it.
- High-volume daily (monitoring, retrieval, issue classify) → **Haiku 4.5**.
- Drafting / judging / prioritization synthesis → **Sonnet 4.6**.
- Escalation reasoning + biweekly intervention design → **Opus 4.7**.
- Memory/retrieval indexing → **text-embedding-3-small**.
Justify each choice in column T.

## Cadence-aware annualization (column E → F factor)

Business day 260 · Calendar day 365 · Weekly 52 · Biweekly 26 · Monthly 12 ·
Quarterly 4 · Annual 1. Match cadence to the operating scope, then set
`Runs per cadence` (D) to the per-cadence volume:

- Account monitoring: D = 750, cadence Business day. (Sample of 18 measured → tokens/run from the harness; volume scaled to 750.)
- Prioritization: D = 1 (one portfolio roll-up), Business day, large input.
- Inbound issue handling: D = 30, Weekly.
- Check-in support: D = 12, Weekly.
- Output quality review: D = sampled count, Weekly.
- Targeted intervention: D = 1, Biweekly.
- Escalation: D = event-driven subset (e.g. 15/business day), document the rate.
- Memory/retrieval: tie to upstream call volume.
- Evaluation/QA: sampled fraction of all outputs, Weekly.

## Multipliers (columns L, M)

- **L Retry/recheck rate** — fraction of calls re-run on malformed output or
  low-confidence (typ. 0.05 simple, 0.10–0.15 complex/escalation).
- **M QA/eval multiplier** — overhead for the judge pass riding on the stage
  (1.0 if QA is its own row; 1.1–1.25 if judging is folded in). Don't double-count.

## Caching / batching (document if assumed)

Per-account context (account row + recent usage + standards) is largely stable
within a day → prompt-caching the shared prefix can cut monitoring input cost
materially (cached input is ~10% of base for Claude). If assumed, note it in
column T and reflect it in the input-token figure, transparently.

## Measured → sheet mapping (column R)

The harness logs real input/output tokens per stage. Convert to a per-run cost
with the **same** fixed pricing for that stage's model:
`R = (in_tokens*in_price + out_tokens*out_price)/1e6`. Then column S
(`R/O - 1`) shows estimate-vs-measured variance — keep |S| small or explain it
in column T. Put the run artifact path in column U.

## Sanity gates before submitting

- [ ] Every required operating area shows "Covered" (sheet D5:D11 + Evaluation/QA + Memory).
- [ ] No row flagged in column V (missing model/cadence/volume/tokens/notes).
- [ ] Utilization (B5) interpreted honestly in Candidate Assumptions.
- [ ] Scenario Analysis filled: Base (1×), Scaled (≈3× volume for 750→2250 or growth), Stress (token-size + price up), Optimized (caching/routing down).
- [ ] Measured rows (R) populated for the stages the implementation actually ran.
