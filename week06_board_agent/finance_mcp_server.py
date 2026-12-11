"""Brightwater finance MCP server, fixed (Week 6 reference).

What changed from the contractor's version:
  * Scope: finance and pipeline aggregates only. No raw SQL, no donor PII, no child data.
    Pipeline rows carry donor ids, never names or contact details.
  * Every tool is read-only except record_pledge, which needs the pledges:write scope.
  * record_pledge is idempotent: the caller passes an idempotency key, and a retry with the
    same key returns the original row instead of inserting a duplicate.
  * Inputs are validated and errors are explicit.

Run:  python -m week06_board_agent.finance_mcp_server            (stdio)
      python -m week06_board_agent.finance_mcp_server --http     (port 8003)
Scopes come from MCP_SCOPES (default "finance:read").
"""
import os
import sys
from datetime import date

from mcp.server.mcpserver import MCPServer

from bw import db

SCOPES = set(os.getenv("MCP_SCOPES", "finance:read").split(","))
mcp = MCPServer("brightwater-finance",
                instructions="Read-only finance and pipeline aggregates for Brightwater's board reporting.")


def need(scope: str):
    if scope not in SCOPES:
        raise PermissionError(f"this server was started without the {scope} scope")


def _year(y: int) -> int:
    if not 2020 <= y <= 2030:
        raise ValueError("year out of range")
    return y


@mcp.tool()
def get_actuals(year: int) -> list[dict]:
    """Monthly actuals by ledger line (rev_* revenue, exp_* expense) for a calendar year."""
    need("finance:read")
    return db.query("select month::text, line, amount::float from actuals where extract(year from month)=%s "
                    "order by month, line", (_year(year),))


@mcp.tool()
def get_budget(year: int) -> list[dict]:
    """Monthly budget by ledger line for a calendar year."""
    need("finance:read")
    return db.query("select month::text, line, amount::float from budget where extract(year from month)=%s "
                    "order by month, line", (_year(year),))


@mcp.tool()
def get_cash_forecast() -> list[dict]:
    """Finance team's current spreadsheet cash forecast (opening, receipts, disbursements, closing)."""
    need("finance:read")
    return db.query("select month::text, opening::float, receipts::float, disbursements::float, closing::float "
                    "from cash_forecast order by month")


@mcp.tool()
def get_receipts_by_portfolio(year: int, through_month: int = 11) -> list[dict]:
    """Posted gift receipts by current portfolio owner for Jan..through_month of a year.
    Capital gifts are reported separately so one-off gifts are visible."""
    need("finance:read")
    return db.query("""
        select coalesce(s.name, 'Unassigned') as portfolio,
               sum(g.amount) filter (where not g.is_capital)::float as receipts_ex_capital,
               coalesce(sum(g.amount) filter (where g.is_capital), 0)::float as capital
        from gifts g join donors d on d.id = g.donor_id
        left join portfolio_assignments a on a.donor_id = d.id and a.end_date is null
        left join staff s on s.id = a.staff_id
        where g.status = 'posted' and extract(year from g.gift_date) = %s
          and extract(month from g.gift_date) <= %s
        group by 1 order by 2 desc""", (_year(year), through_month))


@mcp.tool()
def get_pipeline() -> list[dict]:
    """Open planned asks: donor id, amount, expected date, stage, probability. No names or contact details."""
    need("finance:read")
    return db.query("""select donor_id, amount::float, expected_date::text, stage, probability::float
                       from planned_asks where stage not in ('closed_won','closed_lost') order by expected_date""")


@mcp.tool()
def get_recurring_summary() -> dict:
    """Monthly recurring giving: active total, failing total, and counts."""
    need("finance:read")
    return db.one("""select coalesce(sum(amount) filter (where status='active'),0)::float as active_monthly,
                            count(*) filter (where status='active') as active_plans,
                            coalesce(sum(amount) filter (where status='failing'),0)::float as failing_monthly,
                            count(*) filter (where status='failing') as failing_plans
                     from recurring_plans""")


@mcp.tool()
def get_receipts_window(start: str, end: str) -> dict:
    """Posted receipts between two ISO dates, split into recurring, capital, and other one-off gifts."""
    need("finance:read")
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    return db.one("""select coalesce(sum(amount) filter (where recurring_plan_id is not null),0)::float recurring,
                            coalesce(sum(amount) filter (where is_capital),0)::float capital,
                            coalesce(sum(amount) filter (where recurring_plan_id is null and not is_capital),0)::float
                              one_off
                     from gifts where status='posted' and gift_date between %s and %s""", (s, e))


@mcp.tool()
def record_pledge(donor_id: str, amount: float, expected_date: str, idempotency_key: str) -> dict:
    """Record a pledge. Safe to retry: the same idempotency_key always returns the same pledge."""
    need("pledges:write")
    if amount <= 0 or amount > 1_000_000:
        raise ValueError("amount must be between 0 and 1,000,000")
    date.fromisoformat(expected_date)
    if not db.one("select 1 from donors where id=%s", (donor_id,)):
        raise ValueError("unknown donor")
    db.execute("""insert into pledges (donor_id, amount, expected_date, idempotency_key) values (%s,%s,%s,%s)
                  on conflict (idempotency_key) do nothing""", (donor_id, amount, expected_date, idempotency_key))
    row = db.one("select id::text, donor_id, amount::float, expected_date::text from pledges "
                 "where idempotency_key=%s", (idempotency_key,))
    return {"ok": True, "pledge": row}


if __name__ == "__main__":
    if "--http" in sys.argv:
        mcp.run("streamable-http", host="0.0.0.0", port=int(os.getenv("PORT", "8003")))
    else:
        mcp.run()
