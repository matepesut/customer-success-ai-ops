# Token & Cost Report (measured)

- Tokenizer / mode: **simulated**
- Representative end-to-end runs: **5**
- Sample accounts: **18** → annualized to portfolio of **750**
- Avg cost per end-to-end run (sample, all stages): **$0.3569**
- **Projected annual cost: $934.80** of $50,000 budget (**1.9%** utilization)

| Stage (operating area) | Model | Cadence × runs | Annual runs | Avg in/out tok | Cost/run (R) | Annual $ | Checks P/F |
|---|---|---|---:|---:|---:|---:|---:|
| Account monitoring | Claude Haiku 4.5 | Business day × 750 | 195,000 | 1506/98 | $0.00148 | $409 | 90/0 |
| Account monitoring | Claude Sonnet 4.6 | Business day × 150 | 39,000 | 1584/194 | $0.00702 | $355 | 60/0 |
| Account monitoring | Claude Sonnet 4.6 | Weekly × 150 | 7,800 | 1521/84 | $0.00485 | $54 | 85/0 |
| Prioritization | Claude Sonnet 4.6 | Business day × 1 | 260 | 72917/311 | $0.25805 | $67 | 5/0 |
| Inbound issue handling | Claude Haiku 4.5 | Weekly × 30 | 1,560 | 1610/92 | $0.00161 | $3 | 60/0 |
| Customer check-in support | Claude Sonnet 4.6 | Weekly × 12 | 624 | 1578/159 | $0.00638 | $5 | 60/0 |
| Output quality review | Claude Sonnet 4.6 | Weekly × 40 | 2,080 | 1647/131 | $0.00541 | $15 | 40/0 |
| Targeted intervention planning | Claude Opus 4.7 | Biweekly × 1 | 26 | 964/179 | $0.00916 | $0 | 5/0 |
| Targeted intervention planning | Claude Sonnet 4.6 | Biweekly × 1 | 26 | 972/120 | $0.00311 | $0 | 5/0 |
| 24/7 responsiveness / escalation | Claude Opus 4.7 | Business day × 3 | 780 | 1572/133 | $0.01189 | $13 | 20/0 |
| Memory / context retrieval | text-embedding-3-small | Business day × 765 | 198,900 | 970/0 | $0.00002 | $4 | 0/0 |
| Evaluation / QA | Claude Sonnet 4.6 | Weekly × 50 | 2,600 | 996/29 | $0.00175 | $9 | 0/0 |

**Total annual: $934.80 (1.9% of budget)** (conservative, no-cache estimate)

**Batch-API option** (eligible offline stages at -50%): **$475.60 (0.9%)** — saves $459/yr. Excludes timely stages (inbound triage, 24/7 escalation).
