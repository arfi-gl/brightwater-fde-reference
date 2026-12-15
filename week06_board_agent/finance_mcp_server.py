"""Brightwater finance MCP server, fixed (Week 6 reference).

It reads the client's Ledger API (mock_api/), not the database, so incidents released on the
mock API (slow, flaky, ledger_late) reach the board agent the way they would in real life.

What changed from the contractor's version:
  * Scope: finance and pipeline aggregates only. No raw SQL, no donor PII, no child data.
    Pipeline and gift rows carry donor ids, never names or contact details.
  * Every tool is read-only except record_pledge, which needs the pledges:write scope.
  * record_pledge is idempotent: the caller passes an idempotency key, and a retry with the
    same key returns the original row instead of inserting a duplicate.
  * Reads retry 5xx errors with backoff; inputs are validated and errors are explicit.

Run:  python -m week06_board_agent.finance_mcp_server            (stdio)
      python -m week06_board_agent.finance_mcp_server --http     (streamable HTTP on $PORT, default 8003)
Env:  MCP_SCOPES (default "finance:read"), LEDGER_API_URL + MOCK_API_KEY (default: mock API in-process),
      MCP_TOKEN (if set, HTTP callers must send "Authorization: Bearer <token>").
"""
import os
import sys
from datetime import date

from mcp.server.mcpserver import MCPServer

from bw import ledger

SCOPES = set(os.getenv("MCP_SCOPES", "finance:read").split(","))
RETRIES = 3
mcp = MCPServer("brightwater-finance",
                instructions="Read-only finance and pipeline aggregates for Brightwater's board reporting.")


def need(scope: str):
    if scope not in SCOPES:
        raise PermissionError(f"this server was started without the {scope} scope")


def _get(path, **params):
    need("finance:read")
    return ledger.get(path, retries=RETRIES, **params)


@mcp.tool()
def get_actuals(year: int) -> list[dict]:
    """Monthly actuals by ledger line (rev_* revenue, exp_* expense) for a calendar year."""
    return _get("/ledger/actuals", year=year)


@mcp.tool()
def get_budget(year: int) -> list[dict]:
    """Monthly budget by ledger line for a calendar year."""
    return _get("/ledger/budget", year=year)


@mcp.tool()
def get_cash_forecast() -> list[dict]:
    """Finance team's current spreadsheet cash forecast (opening, receipts, disbursements, closing)."""
    return _get("/ledger/cash-forecast")


@mcp.tool()
def get_receipts_by_portfolio(year: int, through_month: int = 11) -> list[dict]:
    """Posted gift receipts by current portfolio owner for Jan..through_month of a year.
    Capital gifts are reported separately so one-off gifts are visible."""
    rows = _get("/ledger/receipts", year=year, through_month=through_month, by="portfolio")
    return [{"portfolio": r["key"], "receipts_ex_capital": r["receipts_ex_capital"], "capital": r["capital"]}
            for r in rows]


@mcp.tool()
def get_pipeline() -> list[dict]:
    """Open planned asks: donor id, amount, expected date, stage, probability. No names or contact details."""
    return _get("/ledger/pipeline")


@mcp.tool()
def get_recurring_summary() -> dict:
    """Monthly recurring giving: active total, failing total, and counts."""
    return _get("/ledger/recurring-summary")


@mcp.tool()
def get_receipts_window(start: str, end: str) -> dict:
    """Posted receipts between two ISO dates, split into recurring, capital, and other one-off gifts."""
    return _get("/ledger/receipts-window", start=str(date.fromisoformat(start)), end=str(date.fromisoformat(end)))


# ---- drill-downs: the board agent's explain node lets Claude pick from these (at most 3 calls) ----
@mcp.tool()
def receipts_breakdown(year: int, by: str, through_month: int = 11, portfolio: str | None = None) -> list[dict]:
    """Drill-down: posted receipts for Jan..through_month grouped by 'fund', 'channel' or 'month',
    optionally for one portfolio (staff name). Capital gifts are shown separately."""
    if by not in ("fund", "channel", "month"):
        raise ValueError("by must be fund, channel or month")
    return _get("/ledger/receipts", year=year, through_month=through_month, by=by, portfolio=portfolio)


@mcp.tool()
def largest_gifts(year: int, through_month: int = 11, portfolio: str | None = None, limit: int = 5) -> list[dict]:
    """Drill-down: the largest posted gifts in Jan..through_month (donor ids only), optionally for one portfolio."""
    return _get("/ledger/largest-gifts", year=year, through_month=through_month, portfolio=portfolio, limit=limit)


DRILL_DOWN_TOOLS = {"receipts_breakdown", "largest_gifts", "get_recurring_summary"}


@mcp.tool()
def record_pledge(donor_id: str, amount: float, expected_date: str, idempotency_key: str) -> dict:
    """Record a pledge. Safe to retry: the same idempotency_key always returns the same pledge."""
    need("pledges:write")
    if amount <= 0 or amount > 1_000_000:
        raise ValueError("amount must be between 0 and 1,000,000")
    if not idempotency_key:
        raise ValueError("idempotency_key is required")
    row = ledger.request("POST", "/ledger/pledges", retries=RETRIES, headers={"idempotency-key": idempotency_key},
                         json={"donor_id": donor_id, "amount": amount,
                               "expected_date": str(date.fromisoformat(expected_date))})
    return {"ok": True, "pledge": row}


def http_app():
    """Streamable HTTP app for deployment. Render terminates TLS and sets RENDER_EXTERNAL_HOSTNAME;
    when it is set, DNS-rebinding protection only accepts that host."""
    from mcp.server.transport_security import TransportSecuritySettings
    host = os.getenv("RENDER_EXTERNAL_HOSTNAME")
    security = TransportSecuritySettings(allowed_hosts=[host], allowed_origins=[f"https://{host}"]) if host else \
        TransportSecuritySettings(enable_dns_rebinding_protection=False)
    app = mcp.streamable_http_app(host="0.0.0.0", transport_security=security, stateless_http=True)
    token = os.getenv("MCP_TOKEN")
    if not token:
        return app

    async def guarded(scope, receive, send):
        if scope["type"] == "http" and dict(scope["headers"]).get(b"authorization") != f"Bearer {token}".encode():
            from starlette.responses import PlainTextResponse
            return await PlainTextResponse("unauthorized", status_code=401)(scope, receive, send)
        return await app(scope, receive, send)
    return guarded


if __name__ == "__main__":
    if "--http" in sys.argv:
        import uvicorn
        uvicorn.run(http_app(), host="0.0.0.0", port=int(os.getenv("PORT", "8003")))
    else:
        mcp.run()
