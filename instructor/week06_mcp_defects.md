# Week 6 answer key: the contractor's finance MCP server

| # | Defect | Evidence | Fix in `finance_mcp_server.py` |
|---|---|---|---|
| 1 | **Wrong scope: `run_sql` runs any SQL** with the app's database user. An agent (or a prompt injection in any data it reads) can read `children` and `caregiver_notes`, or `delete from gifts`. The server instructions even tell the model to use it. | Ask the agent "how many children are in Ithemba House?" through the server; it answers. | Removed. Only named, read-only aggregate tools. Writes need the `pledges:write` scope. |
| 2 | **Wrong scope: `get_donor` returns everything** (email, address, every contact note) to a board-reporting agent that needs none of it. | Call it and inspect the payload. | Removed. `get_pipeline` returns donor ids, amounts and stages only. |
| 3 | **Duplicates on retry: `record_pledge` is not idempotent**, and it waits on a slow "QuickBooks sync" after the insert. A client that times out and retries inserts the pledge twice. | Start with `PLEDGE_DELAY_S=5`, call with a 2 s client timeout and one retry, then `select count(*) from pledges`. | Caller passes an `idempotency_key`; the insert is `on conflict do nothing` and returns the original row. |
| 4 | No input validation (negative amounts, bad dates, unknown donors). | `record_pledge("nope", -5, "soon")` | Validated with clear errors. |
| 5 | No scopes or auth at all: every client gets every tool. | | `MCP_SCOPES` env per deployment; the board agent runs with `finance:read` only. Over HTTP, `MCP_TOKEN` requires a bearer token, and DNS-rebinding protection accepts only the Render hostname. |
| 6 | **No retries on the Ledger API.** Reads fail outright when the ledger returns 503 (released as the `flaky` incident). | Set `MOCK_FAULTS=flaky` on the mock API and run the board agent a few times. | Reads retry 5xx with backoff (`bw/ledger.py`). Writes retry too, which is only safe because of the idempotency key (defect 3). |

Scheduled incidents for this week go through the mock API (`MOCK_FAULT_SCHEDULE`), for example `flaky` mid-week and `ledger_late` (latest month missing from actuals) the day before the board pack is due. The board agent should report the missing month rather than quietly understate the year.

Grading: learners should show the failing case before and after (a test or a recorded run), not just the patched code.
