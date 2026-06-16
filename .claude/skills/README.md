# Skills for the Customer Success AI Ops assessment

These skills were **copied from** `C:\Users\mpesut2\dev\dnd-anasteja\claude-skills`
and **adapted** for this assessment (B2B SaaS Customer Success AI system). Only
the skills relevant to *designing, costing, building, and documenting* this
workflow were taken; the DND/Next.js-specific skills were left behind.

| Skill | Source skill(s) adapted | Purpose here |
|-------|-------------------------|--------------|
| `cs-ops-architect` | `feature` + `dnd-campaign-helper` front-door pattern, `write-a-skill` conventions | Master front-door: operating scope, dataset, 9 stages → exact token-math labels, model routing, dual-mode harness. |
| `eval-harness` | `tdd` | Eval-driven slices: deterministic checks + LLM-as-judge against `quality_standards.csv`. |
| `token-budget` | `caveman` (token-thrift philosophy) + the sheet's own math requirements | Cost discipline: fixed pricing, routing, cadence annualization to 750 accounts, measured→sheet mapping. |
| `diagnose` | `diagnose` | Debugging the Python harness + the token math sheet. |
| `session-log` | `handoff` | Produce Submission C (Claude Code session log). |

Left behind (not relevant): dnd-5e-cli, dnd-campaign-helper, obsidian-vault,
migrate-to-shoehorn, scaffold-exercises, setup-* , worktree-workflow, integrate,
parallel-lanes, to-issues, to-prd, triage, improve*, prototype, grill-*, zoom-out,
git-guardrails, setup-pre-commit. (Their patterns informed the adaptations above
where useful, e.g. grill-me's stress-test discipline is folded into design review.)
