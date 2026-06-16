---
name: session-log
description: Produce Submission C (the Claude Code Session Log) for the Customer Success assessment — capture tools used, key prompts, files created/modified, errors and debugging steps, outputs accepted/rejected/revised, and how Claude Code shaped the build. Use when writing, updating, or finalizing the session log, or when asked to "log this session" / "write the session log".
---

# Session Log (Submission C)

Adapted from `handoff`. The session log is graded on showing Claude Code used as
a *thinking and building partner*, not a copy-paste source. Keep it factual and
specific; cite real file paths and real errors.

## Where it lives

`session_log.md` at the repo root (and mirror into the submission template if a
Google Doc/Sheet is required — note that the doc must be shared "anyone with the
link can view").

## Maintain it as you go

Append a short entry after each meaningful step rather than reconstructing at the
end. A running log is more honest and more complete.

## Required sections

1. **Tools used** — Claude Code tools (Read, Write, Edit, Bash, Grep, Glob,
   Agent/subagents, Workflow if used), plus any other AI tools and what each did.
2. **Main prompts / prompt summaries** — the load-bearing instructions you gave,
   summarized. Include the architecture/design prompts, not just "fix this".
3. **Files created or modified** — path + one line each. Reference, don't paste.
4. **Errors / issues encountered** — real ones: stack traces, wrong outputs,
   sheet-formula breakage, token-accounting mismatches.
5. **Debugging steps** — the feedback loop built, hypotheses, what fixed it
   (lean on `diagnose`).
6. **Outputs accepted / rejected / revised / corrected** — where you took the
   model's draft, where you overrode it and why (e.g. rejected an inflated token
   estimate; rewrote a vague prompt; tightened a routing rule).
7. **Final notes** — how Claude Code shaped the implementation; what you'd do
   with more time.

## Tone & length

Brief, concrete, skimmable. 60–150 lines. If a section balloons, you're
duplicating an artifact — link to it (README, prompts file, run outputs).

## What to emphasize for the grade

- Decisions where you disagreed with a first draft and corrected it.
- The deterministic feedback loop and evals (shows engineering rigor).
- Cost-discipline tradeoffs (model routing, caching) tied to the token sheet.
- Honest measurement: live-vs-simulated mode, estimate-vs-measured variance.
