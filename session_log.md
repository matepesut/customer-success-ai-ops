# Claude Code Session Log — Customer Success AI System (Submission C)

How Claude Code (Opus 4.8) was used to design, build, debug, and verify the
workflow. Used as a thinking + building partner, not a copy-paste source.

## Tools used

- **Claude Code (Opus 4.8)** — primary agent: reasoning, code authoring, debugging.
- Tools within it: **Bash** (run pipeline/tests, pip, LibreOffice recalc, inspect xlsx via openpyxl), **Write/Edit** (all source), **Read/Grep/Glob** (explore the dataset, skills, template), **AskUserQuestion** (locked stack / measurement mode / scope), **mark_chapter**.
- **tiktoken** (real BPE tokenizer), **openpyxl** (read/fill the xlsx), **anthropic** SDK (live-mode path), **pytest** (eval suite), **LibreOffice headless** (formula recalc check).
- No other AI tools were used.

## Main prompts / instructions given to Claude Code

1. **Setup** — "Copy relevant skills from `dnd-anasteja`, adapt them for this CS
   assessment; familiarize with the synthetic dataset + token math template;
   summarize the task and propose next steps; flag blockers."
2. **Design forks** (answered via AskUserQuestion) — Python CLI package;
   dual-mode (default simulated) measurement; build all three submissions.
3. Standing direction throughout: make the token math **defensible cell-by-cell**,
   keep cost discipline, run on the **provided** data, and produce **measured**
   per-stage token/cost.

## Files Claude Code created / modified

- `.claude/skills/{cs-ops-architect,eval-harness,token-budget,diagnose,session-log}/SKILL.md` + `README.md` — 5 skills adapted from the dnd-anasteja set (from `feature`/`tdd`/`caveman`/`diagnose`/`handoff`).
- `workflow/` — `config.py` (pricing/routing/cadence), `data.py` (CSV load + account-360), `llm.py` (dual-mode client + tiktoken + cost), `prompts.py` (templates + cached playbook), `simulate.py` (representative outputs + decision logic), `checks.py` (deterministic evals), `stages.py` (9-stage orchestration), `report.py` (annualization), `run.py` (entry point).
- `scripts/fill_token_sheet.py` — writes the completed Token Math xlsx from measured data.
- `tests/test_checks.py` — 8-test eval suite.
- `README.md`, `requirements.txt`, `session_log.md`, `outputs/` (5 runs + token report), `AI_System_Design_Assessment_Token_Math_COMPLETED.xlsx`.

## Errors / issues encountered & debugging

1. **Windows console UnicodeEncodeError** on the `→` glyph (cp1250). *Fix:* `sys.stdout.reconfigure(encoding="utf-8")` in `run.py`; report file already written UTF-8.
2. **Broken string literals** — a scripted bulk-replace injected real newlines into `PLAYBOOK + "\n\n"`, giving `SyntaxError: unterminated string literal`. *Debug loop:* `ast.parse` as a fast pass/fail. *Fix:* rewrote `prompts.py` cleanly with a `_SEP` constant instead of inline escapes.
3. **Implausible 0.5% budget utilization** — first runs priced the *intentionally tiny* synthetic prompts, which would fail "defensible cell-by-cell". *Diagnosis:* token sizes were unrealistically small vs production. *Fix:* added a realistic cached operating playbook + a 90-day account-360 context (production-representative sizing) and a tiered Sonnet deep-dive workload; documented the efficiency honestly rather than inflating numbers.
4. **Eval caught a real rubric bug** — `test_quality_flags_vague_executive_update` failed: "we will update you soon" was scored *actionable* because the heuristic matched the bare word "will". *Fix:* tightened actionability to require a concrete structural marker (plan/phase/step/owner/schedule…) and made any failed standard force at least a "revise". Re-ran → 8/8 green and verdicts now match human judgment.
5. **`#VALUE!` on LibreOffice recalc** — traced to LibreOffice's lack of `XLOOKUP` support (the template's price/cadence lookups use it), not a file defect. Verified the logic independently by replicating every formula in Python (B4 = $807.48, exact match) and confirmed Google Sheets/modern Excel support XLOOKUP. Left the template formulas untouched per the rules; set `fullCalcOnLoad` so the target tool recalculates on open.

## Major outputs accepted / rejected / revised

- **Accepted:** dual-mode harness design; tiered routing; deterministic-checks + LLM-judge two-layer evals; cached-playbook cost model.
- **Rejected:** inflating token volumes to "hit" $50k (explicitly penalized) — chose an honest ~1.6% base + a naive-vs-optimized **Scenario Analysis** that shows the budget is right-sized (Stress/naive = 126%).
- **Revised:** the quality-review rubric heuristic (see issue 4); the architecture summary tightened to 4 sentences; per-stage `T` notes rewritten to justify each cell's volume/model/caching.
- **Corrected:** removed one mis-applied template dropdown (a model-tier list sitting on the numeric input-tokens column) so the data cells validate cleanly; did **not** touch any formula or pricing cell.

## Tier 2 round — fleet review + 7 improvement slices

After the first build, a 6-agent review fleet (via the Workflow tool) verified every
gradable element and found a small cluster of real cracks. Tier 1 fixes (caching
prose↔math, a QS005 no-op, unit-economics, memo appendices, playbook token count)
were applied, then 7 vertical slices: **T-A** regression gate + stale-run hygiene;
**T-D** differentiated deep-dive (root-cause/recovery/expansion schema); **T-C**
honest variance S (R = real measured cost incl. cache/overhead vs conservative
analytic O); **T-F** renewal/expansion forecasting + intervention outcome
measurement; **T-E** golden-label eval set (~92%/88%, surfaces real disagreements);
**T-B** live-mode correctness (cache_control breakpoint, confirmed-cache-only
billing, context-fact re-injection — surfaced a real `contract_value` KeyError in
live mode); **T-G** batch-API option. Final: 12 stages, 20 tests, regression +
eval gates green, verify 87/87, annual ≈$935 (1.9%) / batch ≈$476 (0.9%). The
authoritative record of decisions/corrections is the **AI Build Process Memo**
(Submission C); these figures supersede the $807 numbers above.

## Final notes — how Claude Code shaped the implementation

Claude Code was most valuable at the **seams**: building a fast deterministic
feedback loop (`pytest` + `ast.parse` + a Python re-implementation of the sheet
formulas) so every change was verified in seconds, and pushing back on the
first "looks fine" numbers (0.5% utilization) until the cost model was both
honest and defensible. The adapted skills (`token-budget`, `eval-harness`,
`diagnose`) kept the work anchored to the assessment's actual grading
dimensions. With more time: wire a real `--profile live` run to populate column
R from the API, and expand the eval-judge into a scored regression gate over all
five runs.
