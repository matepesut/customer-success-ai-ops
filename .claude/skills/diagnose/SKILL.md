---
name: diagnose
description: Disciplined debugging loop for the Customer Success workflow harness — build a fast deterministic feedback loop, reproduce, rank hypotheses, instrument, fix, regression-test. Use when the harness throws, a stage produces wrong/empty output, token accounting looks off, the runner hangs, or the token math sheet won't open/recalculate.
---

# Diagnose (workflow harness)

Adapted from the engineering `diagnose` skill for this Python simulation.
Skip phases only when explicitly justified.

## Phase 1 — Build a feedback loop (this is the skill)

Get a fast, deterministic pass/fail signal before staring at code. In order of
preference:

1. **Run one stage on one account** — the harness should expose a way to run a
   single stage (e.g. `python -m workflow.run --stage monitoring --account A008`)
   so you don't re-run the whole pipeline to see one bug.
2. **pytest on the deterministic checks** — `pytest -k <stage>` reproduces a
   schema/routing failure in seconds.
3. **Simulated mode** — run with no API key so outputs are scripted and
   deterministic; isolates harness/accounting bugs from model variance.
4. **Token-accounting probe** — a tiny script that feeds a known string to the
   tokenizer and asserts the counted/priced cost matches a hand calculation.
5. **Sheet recalculation** — open the xlsx with openpyxl `data_only=False` to
   inspect formulas; LibreOffice headless (`soffice --headless --convert-to`)
   to force a recalc and see computed values.

A 2-second deterministic loop is the goal. Pin any randomness (seed scripted
outputs; don't depend on wall-clock).

## Phase 2 — Reproduce

Run the loop, watch the *exact* failure the report described. Confirm it's the
same bug, reproducible across runs.

## Phase 3 — Hypothesise

List 3–5 ranked, falsifiable hypotheses before changing anything. Common roots
in this repo:
- CSV parsing (encoding, header drift, `quality_standard_ids` is `;`-delimited).
- Model JSON not parsing → fallback path masking the real output.
- Token counter counting the wrong string (system vs user vs full assembled prompt).
- Cadence/volume mismatch inflating annual cost (D × F double-counting).
- Sheet formula columns (F/J/K/N/O/P/Q) accidentally overwritten with literals.

## Phase 4 — Instrument

One variable at a time. Tag debug logs with a unique prefix (`[DBG-xxxx]`) so
cleanup is one grep. Prefer asserting on the boundary that separates two
hypotheses over logging everything.

## Phase 5 — Fix + regression test

Turn the minimised repro into a deterministic check (pytest) at the right seam,
watch it fail, fix, watch it pass, then re-run the full end-to-end pipeline on
the synthetic data.

## Phase 6 — Cleanup

- [ ] Original repro gone.
- [ ] Regression check added (or absence-of-seam noted).
- [ ] All `[DBG-...]` removed.
- [ ] Root cause stated in the session log (Submission C).

## Known gotchas

- Excel array-formula cells (F/J/K) read back as `ArrayFormula` objects in
  openpyxl — write data cells (A,B,C,D,E,G,H,I,L,M,R,T,U) only; never touch
  formula columns.
- `data_only=True` returns `None` for formulas unless the file was last saved by
  a real spreadsheet app — use a headless recalc to populate cached values.
- Simulated-mode token counts won't byte-match a live API's tokenizer; that's
  expected — document the method, don't chase it as a bug.
