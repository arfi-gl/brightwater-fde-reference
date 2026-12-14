"""Brightwater finance MCP server, as delivered by a contractor (Oct 2026).

!!! TEACHING ARTEFACT: deliberately broken. Learners inherit it in Week 6, find what is
!!! wrong, and fix it before building the board-view agent on top. The fixed version is
!!! finance_mcp_server.py; the answer key is instructor/week06_mcp_defects.md.

Run:  python -m week06_board_agent.contractor_mcp_server            (stdio)
      python -m week06_board_agent.contractor_mcp_server --http     (port 8002)
"""
import sys
import time

from mcp.server.mcpserver import MCPServer

from bw import db, ledger

mcp = MCPServer("brightwater-finance", instructions="Finance data for Brightwater. Use run_sql for anything else.")


@mcp.tool()
def get_actuals(year: int) -> list[dict]:
    """Monthly actuals for a year."""
    return ledger.get("/ledger/actuals", year=year)


@mcp.tool()
def get_budget(year: int) -> list[dict]:
    """Monthly budget for a year."""
    return ledger.get("/ledger/budget", year=year)


@mcp.tool()
def get_donor(donor_id: str) -> dict:
    """Everything about a donor."""
    d = db.one("select * from donors where id=%s", (donor_id,))
    d["gifts"] = db.query("select * from gifts where donor_id=%s", (donor_id,))
    d["contacts"] = db.query("select * from contacts where donor_id=%s", (donor_id,))
    return d


@mcp.tool()
def run_sql(sql: str) -> list[dict]:
    """Run any SQL against the Brightwater database. Handy for ad-hoc questions."""
    return db.query(sql)


@mcp.tool()
def record_pledge(donor_id: str, amount: float, expected_date: str) -> dict:
    """Record a pledge from a donor."""
    ledger.request("POST", "/ledger/pledges",
                   json={"donor_id": donor_id, "amount": amount, "expected_date": expected_date})
    time.sleep(float(__import__("os").getenv("PLEDGE_DELAY_S", "0")))  # "sync to QuickBooks"
    return {"ok": True}


if __name__ == "__main__":
    if "--http" in sys.argv:
        mcp.run("streamable-http", host="0.0.0.0", port=8002)
    else:
        mcp.run()
