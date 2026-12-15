"""Week 6: the expected board numbers. GL gives this test to learners with FORECAST_METHOD.md;
their graph and MCP wiring must reproduce these figures from the seeded data (as of 30 Nov 2026)."""
import pytest

from week06_board_agent.board_agent import board_view


@pytest.fixture(scope="module")
def state():
    return board_view("2026-11-30")


def test_revenue_year_to_date(state):
    r = state["metrics"]
    assert r["revenue"] == {"actual": 1_555_618, "budget": 1_498_855, "last_year": 1_311_231}
    assert r["revenue_vs_ly_pct"] == 18.6
    assert r["revenue_vs_budget"] == 56_763


def test_ben_portfolio_drop_is_the_capital_gift(state):
    ben = next(p for p in state["metrics"]["portfolios"] if p["portfolio"] == "Ben Adeyemi")
    assert ben["change_pct"] == -28.0
    assert ben["change_ex_capital_pct"] == -4.8
    assert ben["last_year_capital"] == 85_000


def test_forecast_windows(state):
    w = state["forecast"]["windows"]
    assert state["forecast"]["growth_ex_capital"] == 1.269
    assert (w[30]["low"], w[30]["expected"], w[30]["high"]) == (353_856, 439_149, 493_747)
    assert (w[60]["low"], w[60]["expected"], w[60]["high"]) == (500_090, 642_786, 720_056)
    assert (w[90]["low"], w[90]["expected"], w[90]["high"]) == (569_424, 756_160, 866_525)
    assert [w[d]["finance_spreadsheet"] for d in (30, 60, 90)] == [520_000, 615_000, 703_000]


def test_issues_for_the_board(state):
    checks = " ".join(state["checks"])
    assert "$150,000 of capital gifts this year; none received" in checks
    assert "Ben Adeyemi's portfolio is down 28.0%" in checks
    assert "9 monthly sponsorships" in checks
