from week06_board_agent.board_agent import board_view
from week08_nba_agent import board_evals, evals


def test_board_view_flags_the_story():
    s = board_view("2026-11-30")
    assert 15 <= s["metrics"]["revenue_vs_ly_pct"] <= 20
    assert any("Ben Adeyemi" in c and "capital" in c for c in s["checks"])
    assert any("capital gifts this year; none received" in c for c in s["checks"])
    w = s["forecast"]["windows"]
    assert w[30]["low"] <= w[30]["expected"] <= w[30]["high"] <= w[90]["high"]
    assert "## Receipts forecast" in s["report"]


def test_nba_release_gate_offline():
    assert evals.run() is True


def test_board_accuracy_gate_offline():
    assert board_evals.run() is True


def test_board_view_is_traced():
    import json
    s = board_view("2026-11-30")
    spans = [json.loads(l) for l in open(s["trace"])]
    names = [x.get("name") for x in spans if x["kind"] == "span"]
    assert {"fetch", "check", "explain", "narrate", "render"} <= set(names)
    assert any(n.startswith("drill_down:") for n in names)
