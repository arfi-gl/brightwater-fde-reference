# Hands-on demos (GL video production)

Each week's GL hands-on is a set of short technique demos (D1, D2, ...) placed between the faculty
chunks, as listed in the master sheet's Hands-on column. A demo teaches one technique on a slice of
Brightwater, then hands over to the learner ("Your turn"). **A demo never touches a graded defect,
the inherited system learners must diagnose, or the full deliverable.**

Code demos that need their own material live here. They run offline (no API key) in CI, and live
when `ANTHROPIC_API_KEY` is set, which is how they should be recorded.

| Week | Demo | What it shows | Where |
|---|---|---|---|
| 1 | D3 Logging a defect | The demo defect: full donor records printed to the Render logs (`week01_vendor_followup/app.py`, the `print("DRAFTING FOR", ...)` line). Defect 9 on the answer key; ungraded. | vendor app |
| 2 | D1 Fixing a defect with a test | Same defect: a failing test that reads the logs, then the fix. | vendor app, `tests/` |
| 2 | D2 A rule in code | `MAJOR_DONOR_MIN` in `week02_workflow/selection.py` and `test_lapsed_major_uses_the_named_threshold`. | reference build |
| 2 | D3 Schema and retry | `Letter` schema and `validate()` on one draft; the retry with failed checks as feedback in `pipeline.run`. | reference build |
| 6 | D1 A minimal MCP server | One read-only tool, called from a client. | `python -m demos.w6_minimal_mcp` |
| 6 | D2 Retries and safe repeat calls | A "log a note" tool that duplicates on retry, then the idempotency-key fix. Not the contractor's server. | `python -m demos.w6_idempotent_note` |
| 6 | D3 A bounded tool-choice node | LangGraph with two tools; Claude may call at most three times, enforced in code. | `python -m demos.w6_bounded_tools` |
| 8 | D1, D4 A minimal agent, and a loop in a trace | One-tool Claude Agent SDK agent with a step limit; `--loop` makes it re-read the same record so the trace shows the loop. Not the next-best-action agent. | `python -m demos.w8_minimal_agent [--loop]` |
| 9 | D2 Images as input | Strip location data from a sample photo and ask Claude one yes/no question with a schema. | `python -m demos.w9_photo_question` |
| 9 | D1, D3 Mapping a pipeline; consent gate and audit log | Shown on the Week 2 workflow (do-not-contact as a gate, an `app_events` row per review), not on the volunteer's pipeline. | reference build |

Weeks 3, 4 and 7 demos use the reference build directly (`cost_model.py`, `adoption.py`, `ci.yml`,
`week07_ship/`). Demos D5 ("Check your work") run the week's self-check: see `starters/`.
