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
