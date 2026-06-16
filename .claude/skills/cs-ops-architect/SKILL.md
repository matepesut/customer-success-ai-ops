---
name: cs-ops-architect
description: Front-door skill for the Customer Success AI operations system (Crossover assessment). Describes the operating scope, synthetic dataset, the nine workflow stages and their exact token-math operating-area labels, tiered model routing, and the dual-mode (live/simulated) measurement harness. Use when working on the crossover CS workflow, account review, prioritization, inbound issue routing, check-in support, quality review, interventions, escalation, or the token math sheet.
---

# Customer Success Ops Architect

The master skill for this repo. Every request lands here first, then routes into
`eval-harness` (build/verify stages), `token-budget` (cost math), `diagnose`
(bugs), or `session-log` (Submission C).

## What we are building

An AI system that runs core customer-success operational work for a B2B SaaS
portfolio of **~750 accounts** against a fixed **$50,000/year token budget**.
The deliverable is a *runnable simulation* on the provided synthetic data, plus
a defensible token-math sheet, plus a session log.

## Operating scope (drives the token math cadences)

| Area | Volume | Cadence |
|------|--------|---------|
| Account health review | 750 accounts | Business day (260) |
| Portfolio prioritization | 1 portfolio roll-up | Business day (260) |
| Inbound issue handling | ~30 issues/week | Weekly (52) |
| Customer check-in support | ~12 check-ins/week | Weekly (52) |
| Output quality review | weekly sample | Weekly (52) |
| Targeted intervention | 1 segment | Biweekly (26) |
| 24/7 responsiveness / escalation | event-driven subset | Business/Calendar day |
| Memory / context retrieval | per run | per upstream call |
| Evaluation / QA | sampled | Weekly (52) |

## The nine stages → exact token-math operating-area labels

The token sheet's coverage check matches these strings **exactly** (column B).
Use them verbatim:

1. `Account monitoring` — per-account health synthesis (usage trend, tickets, NPS, renewal proximity).
2. `Prioritization` — portfolio-level ranking + pattern detection; who needs attention today.
3. `Inbound issue handling` — classify each support ticket → resolve / follow-up / escalate.
4. `Customer check-in support` — prep brief from prior call notes + scheduled topics; continuity.
5. `Output quality review` — score junior_outputs against quality_standards; route corrections.
6. `Targeted intervention planning` — design + measure a corrective action for a declining segment.
7. `24/7 responsiveness / escalation` — deeper reasoning for high-severity events.
8. `Memory / context retrieval` — assemble per-account context (cheap; embeddings-class).
9. `Evaluation / QA` — LLM-as-judge + deterministic checks over sampled outputs.

## Dataset (synthetic_data_central/)

- `accounts.csv` — 18 accounts: segment, contract_value, renewal_date, health now/prev, usage_trend, ticket_count_30d, nps, expansion_signal, last_contact, notes.
- `usage_events.csv` — 3 weekly snapshots/account: active_users, key_feature_users, login_frequency, usage_trend, notable_change.
- `support_tickets.csv` — inbound issues: severity, sentiment, frontline_notes, status.
- `call_notes.csv` — prior conversations: goal, risk_or_blocker, follow_up_items.
- `scheduled_checkins.csv` — upcoming check-ins: type, priority, topics_to_cover.
- `junior_outputs.csv` — drafts to review, each tagged with quality_standard_ids.
- `quality_standards.csv` — QS001–QS006 rubric.

The 18 accounts are the **representative sample**; the token math annualizes to
the full 750. Document that scaling explicitly (see `token-budget`).

## Tiered model routing (cost discipline)

Cheap model for high-volume/simple, strong model only for reasoning/drafting.

- **Triage / classification / extraction** → `Claude Haiku 4.5` (in $1 / out $5 /1M). Account monitoring, issue classification, retrieval framing.
- **Drafting / judging / check-in prep** → `Claude Sonnet 4.6` (in $3 / out $15). Check-in briefs, quality-review judging, prioritization synthesis.
- **Escalation / intervention design** → `Claude Opus 4.7` (in $5 / out $25). Only event-driven escalations and biweekly intervention plans.
- **Retrieval indexing** → `text-embedding-3-small` (in $0.02) for memory, when semantic search is used.

Pricing is fixed by the template's Pricing Reference tab — never invent prices.

## Measurement harness (dual mode)

The runnable workflow must produce **measured token counts by stage**:

- **Live mode** (if `ANTHROPIC_API_KEY` set): call the real API; read
  `usage.input_tokens` / `usage.output_tokens` from the response — gold-standard
  measurement.
- **Simulated mode** (default, no key): a local tokenizer counts the *real*
  assembled prompt and a representative scripted output; same accounting path.

Both modes price tokens with the template's Pricing Reference so column R
(measured) and column O (estimated) are directly comparable. See `token-budget`.

## Deliverables

- **A — Token Math Sheet**: one row per stage; fill A,B,C,D,E,G,H,I,L,M,T,U and R (from measured runs). F,J,K,N,O,P,Q,S,V are formulas — never overwrite.
- **B — Implementation**: README + single entry point + ≥5 end-to-end runs + saved outputs + per-stage token/cost logs.
- **C — Session Log**: see `session-log`.
