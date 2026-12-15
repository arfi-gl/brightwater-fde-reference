import asyncio

import pytest
from mcp import Client

from bw import db
from week06_board_agent import contractor_mcp_server, finance_mcp_server
from week06_board_agent.board_agent import tool_result


def call(server, tool, args):
    async def go():
        async with Client(server) as c:
            return await c.call_tool(tool, args)
    return asyncio.run(go())


def tools(server):
    async def go():
        async with Client(server) as c:
            return {t.name for t in (await c.list_tools()).tools}
    return asyncio.run(go())


def test_fixed_server_has_no_raw_sql_or_pii_tools():
    names = tools(finance_mcp_server.mcp)
    assert "run_sql" not in names and "get_donor" not in names


def test_fixed_server_cannot_read_children():
    for name in tools(finance_mcp_server.mcp):
        assert "child" not in name


def test_pledge_needs_write_scope():
    r = call(finance_mcp_server.mcp, "record_pledge",
             {"donor_id": "d0001", "amount": 100, "expected_date": "2027-01-01", "idempotency_key": "k1"})
    assert r.is_error


def test_pledge_is_idempotent(fresh_db, monkeypatch):
    monkeypatch.setattr(finance_mcp_server, "SCOPES", {"finance:read", "pledges:write"})
    args = {"donor_id": "d0001", "amount": 500, "expected_date": "2027-01-15", "idempotency_key": "retry-1"}
    a = tool_result(call(finance_mcp_server.mcp, "record_pledge", args))
    b = tool_result(call(finance_mcp_server.mcp, "record_pledge", args))   # client retry
    assert a["pledge"]["id"] == b["pledge"]["id"]
    assert db.one("select count(*) n from pledges")["n"] == 1


def test_contractor_server_duplicates_on_retry(fresh_db):
    """Documents the inherited defect: a retry creates a second pledge."""
    args = {"donor_id": "d0001", "amount": 500, "expected_date": "2027-01-15"}
    call(contractor_mcp_server.mcp, "record_pledge", args)
    call(contractor_mcp_server.mcp, "record_pledge", args)
    assert db.one("select count(*) n from pledges")["n"] == 2


def test_contractor_server_exposes_children():
    """Documents the inherited defect: run_sql reaches child data."""
    r = tool_result(call(contractor_mcp_server.mcp, "run_sql", {"sql": "select count(*) n from children"}))
    assert r[0]["n"] == 30


# ---- the server reads the mock Ledger API, so incidents released there reach it ----
def _fail_first_call(monkeypatch):
    from mock_api import app as mock
    seq = iter([0.0])
    monkeypatch.setenv("MOCK_FAULTS", "flaky")
    monkeypatch.setattr(mock.random, "random", lambda: next(seq, 1.0))


def test_fixed_server_retries_a_flaky_ledger(monkeypatch):
    _fail_first_call(monkeypatch)
    r = call(finance_mcp_server.mcp, "get_actuals", {"year": 2026})
    assert not r.is_error and len(tool_result(r)) > 0


def test_contractor_server_fails_on_a_flaky_ledger(monkeypatch):
    """Documents the inherited defect: no retries."""
    _fail_first_call(monkeypatch)
    assert call(contractor_mcp_server.mcp, "get_actuals", {"year": 2026}).is_error


def test_scheduled_ledger_late_blocks_the_board_view(monkeypatch):
    from week06_board_agent.board_agent import board_view
    monkeypatch.setenv("MOCK_FAULT_SCHEDULE", "2026-01-01:ledger_late")
    s = board_view("2026-11-30")
    assert s["blocked"] and "month-end close" in s["report"]


def test_explain_node_uses_at_most_three_drill_downs():
    from week06_board_agent.board_agent import MAX_DRILL_DOWNS, board_view
    s = board_view("2026-11-30")
    calls = s["explanation"]["calls"]
    assert 1 <= len(calls) <= MAX_DRILL_DOWNS
    assert all(c["tool"] in finance_mcp_server.DRILL_DOWN_TOOLS for c in calls)
    assert "Drill-downs used" in s["report"]


def test_drill_downs_carry_no_donor_names():
    rows = tool_result(call(finance_mcp_server.mcp, "largest_gifts", {"year": 2025, "limit": 5}))
    assert rows and all(set(r) == {"donor_id", "amount", "gift_date", "fund", "channel", "is_capital"} for r in rows)
