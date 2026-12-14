"""The hands-on demos run offline, so they can't rot between recordings."""
from demos import w6_bounded_tools, w6_idempotent_note, w6_minimal_mcp, w8_minimal_agent, w9_photo_question


def test_minimal_mcp_server():
    import asyncio
    r = asyncio.run(w6_minimal_mcp.main())
    assert r["donors"] > 0 and "name" not in str(r).lower()


def test_retry_duplicates_until_idempotency_key():
    naive, same = w6_idempotent_note.main()
    assert naive == 2 and same


def test_bounded_tool_node_respects_the_limit():
    out = w6_bounded_tools.main()
    assert 0 < len(out["calls"]) <= w6_bounded_tools.MAX_CALLS


def test_minimal_agent_and_loop_trace():
    assert w8_minimal_agent.main()["calls"] == 1
    assert w8_minimal_agent.main(loop=True)["calls"] > 3


def test_photo_question_strips_location():
    before, after, _ = w9_photo_question.main()
    assert before > 0 and after == 0
