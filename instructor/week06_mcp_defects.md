# Week 6 answer key: the contractor's finance MCP server

| # | Defect | Evidence | Fix in `finance_mcp_server.py` |
|---|---|---|---|
| 1 | **Wrong scope: `run_sql` runs any SQL** with the app's database user. An agent (or a prompt injection in any data it reads) can read `children` and `caregiver_notes`, or `delete from gifts`. The server instructions even tell the model to use it. | Ask the agent "how many children are in Ithemba House?" through the server; it answers. | Removed. Only named, read-only aggregate tools. Writes need the `pledges:write` scope. |
| 2 | **Wrong scope: `get_donor` returns everything** (email, address, every contact note) to a board-reporting agent that needs none of it. | Call it and inspect the payload. | Removed. `get_pipeline` returns donor ids, amounts and stages only. |
| 3 | **Duplicates on retry: `record_pledge` is not idempotent**, and it waits on a slow "QuickBooks sync" after the insert. A client that times out and retries inserts the pledge twice. | Start with `PLEDGE_DELAY_S=5`, call with a 2 s client timeout and one retry, then `select count(*) from pledges`. | Caller passes an `idempotency_key`; the insert is `on conflict do nothing` and returns the original row. |
| 4 | No input validation (negative amounts, bad dates, unknown donors). | `record_pledge("nope", -5, "soon")` | Validated with clear errors. |
| 5 | No scopes or auth at all: every client gets every tool. | | `MCP_SCOPES` env per deployment; the board agent runs with `finance:read` only. When deployed over HTTP, put it behind a token (Week 6 core: OAuth and API keys). |

Grading: learners should show the failing case before and after (a test or a recorded run), not just the patched code.
