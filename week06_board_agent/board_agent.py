r"""Board view + 30/60/90-day forecast: a deterministic agent built with LangGraph.

The graph is fixed: code decides which MCP tools to call and in what order; Claude only
writes the narrative from numbers the graph has already computed and checked. That is the
"deterministic agent" stage of the course spine.

    fetch -> analyse -> forecast -> check --ok--> narrate -> render
                                         \--blocked----------> render

    python -m week06_board_agent.board_agent            # prints the board view
Set FINANCE_MCP_URL to use a deployed MCP server; otherwise it connects in-process.
"""
import asyncio
import json
import os
from datetime import date, timedelta
from typing import TypedDict

from langgraph.graph import END, StateGraph
from mcp import Client

from bw import config, llm


class State(TypedDict, total=False):
    as_of: str
    data: dict
    metrics: dict
    forecast: dict
    checks: list
    blocked: bool
    narrative: str
    report: str


def _server():
    url = os.getenv("FINANCE_MCP_URL")
    if url:
        return url
    from week06_board_agent.finance_mcp_server import mcp
    return mcp


def tool_result(r):
    """Structured result of an MCP tool call (lists come back wrapped as {"result": [...]})."""
    sc = r.structured_content
    if isinstance(sc, dict) and set(sc) == {"result"}:
        return sc["result"]
    return sc if sc is not None else json.loads(r.content[0].text)


async def _call_all(calls: dict[str, tuple[str, dict]]) -> dict:
    out = {}
    async with Client(_server()) as c:
        for key, (tool, args) in calls.items():
            r = await c.call_tool(tool, args)
            if r.is_error:
                raise RuntimeError(f"{tool} failed: {r.content[0].text}")
            out[key] = tool_result(r)
    return out


# ---------------- nodes ----------------
def fetch(state: State) -> State:
    as_of = date.fromisoformat(state["as_of"])
    y, m = as_of.year, as_of.month
    ly = lambda d: d.replace(year=d.year - 1)
    calls = {
        "actuals": ("get_actuals", {"year": y}),
        "actuals_ly": ("get_actuals", {"year": y - 1}),
        "budget": ("get_budget", {"year": y}),
        "portfolio": ("get_receipts_by_portfolio", {"year": y, "through_month": m}),
        "portfolio_ly": ("get_receipts_by_portfolio", {"year": y - 1, "through_month": m}),
        "pipeline": ("get_pipeline", {}),
        "recurring": ("get_recurring_summary", {}),
        "cash": ("get_cash_forecast", {}),
    }
    for days in (30, 60, 90):
        calls[f"ly_{days}"] = ("get_receipts_window", {"start": str(ly(as_of + timedelta(days=1))),
                                                         "end": str(ly(as_of + timedelta(days=days)))})
    return {"data": asyncio.run(_call_all(calls))}


def _sum(rows, month_max: int, prefix: str = "rev_", line: str | None = None):
    return sum(r["amount"] for r in rows if int(r["month"][5:7]) <= month_max
               and (r["line"] == line if line else r["line"].startswith(prefix)))


def analyse(state: State) -> State:
    d, m = state["data"], date.fromisoformat(state["as_of"]).month
    lines = sorted({r["line"] for r in d["budget"]})
    table = []
    for ln in lines:
        a, b, l = _sum(d["actuals"], m, line=ln), _sum(d["budget"], m, line=ln), _sum(d["actuals_ly"], m, line=ln)
        table.append(dict(line=ln, actual=round(a), budget=round(b), last_year=round(l),
                          vs_budget=round(a - b), vs_ly_pct=round((a / l - 1) * 100, 1) if l else None))
    rev = [t for t in table if t["line"].startswith("rev_")]
    tot = {k: sum(t[k] for t in rev) for k in ("actual", "budget", "last_year")}
    ly = {p["portfolio"]: p for p in d["portfolio_ly"]}
    ports = []
    for p in d["portfolio"]:
        prev = ly.get(p["portfolio"], {"receipts_ex_capital": 0, "capital": 0})
        now_t, prev_t = p["receipts_ex_capital"] + p["capital"], prev["receipts_ex_capital"] + prev["capital"]
        ports.append(dict(portfolio=p["portfolio"], ytd=round(now_t), last_year=round(prev_t),
                          change_pct=round((now_t / prev_t - 1) * 100, 1) if prev_t else None,
                          last_year_capital=round(prev["capital"]),
                          change_ex_capital_pct=round((p["receipts_ex_capital"] / prev["receipts_ex_capital"] - 1)
                                                      * 100, 1) if prev["receipts_ex_capital"] else None))
    return {"metrics": dict(lines=table, revenue=tot,
                            revenue_vs_ly_pct=round((tot["actual"] / tot["last_year"] - 1) * 100, 1),
                            revenue_vs_budget=round(tot["actual"] - tot["budget"]), portfolios=ports)}


def forecast(state: State) -> State:
    d = state["data"]
    as_of = date.fromisoformat(state["as_of"])
    ex_cap_now = sum(p["receipts_ex_capital"] for p in d["portfolio"])
    ex_cap_ly = sum(p["receipts_ex_capital"] for p in d["portfolio_ly"])
    growth = ex_cap_now / ex_cap_ly if ex_cap_ly else 1.0
    rec = d["recurring"]["active_monthly"]
    out = {}
    for days in (30, 60, 90):
        end = as_of + timedelta(days=days)
        pipe = [p for p in d["pipeline"] if as_of < date.fromisoformat(p["expected_date"]) <= end]
        weighted = sum(p["amount"] * p["probability"] for p in pipe)
        base = d[f"ly_{days}"]["one_off"] * growth
        recurring = rec * days / 30
        out[days] = dict(recurring=round(recurring), pipeline_weighted=round(weighted), baseline_one_off=round(base),
                         expected=round(recurring + weighted + base),
                         low=round(recurring * 0.95 + weighted * 0.5 + base * 0.85),
                         high=round(recurring + sum(p["amount"] for p in pipe if p["probability"] >= 0.5)
                                    + base * 1.1),
                         pipeline_items=len(pipe))
    # compare with finance's spreadsheet (cumulative receipts from month 1)
    cum, excel = 0, {}
    for i, row in enumerate(d["cash"][:3]):
        cum += row["receipts"]
        excel[(i + 1) * 30] = round(cum)
    for k in out:
        out[k]["finance_spreadsheet"] = excel.get(k)
    return {"forecast": dict(windows=out, growth_ex_capital=round(growth, 3))}


def check(state: State) -> State:
    checks, blocked = [], False
    m, f, d = state["metrics"], state["forecast"], state["data"]
    if not d["actuals"]:
        checks.append("BLOCKING: no actuals returned for the current year")
        blocked = True
    cap = next((l for l in m["lines"] if l["line"] == "rev_capital"), None)
    if cap and cap["budget"] > 0 and cap["actual"] == 0:
        checks.append(f"Budget assumed ${cap['budget']:,} of capital gifts this year; none received.")
    for p in m["portfolios"]:
        if p["change_pct"] is not None and p["change_pct"] < -15:
            note = (f" Last year included ${p['last_year_capital']:,} of one-off capital gifts."
                    if p["last_year_capital"] else "")
            checks.append(f"{p['portfolio']}'s portfolio is down {abs(p['change_pct'])}% year to date "
                          f"({p['change_ex_capital_pct']}% excluding capital).{note}")
    w30 = f["windows"][30]
    if w30["finance_spreadsheet"] and w30["finance_spreadsheet"] > w30["high"] * 1.1:
        checks.append(f"Finance's spreadsheet expects ${w30['finance_spreadsheet']:,} in the next 30 days; "
                      f"this model's high case is ${w30['high']:,}.")
    rc = d["recurring"]
    if rc["failing_plans"]:
        checks.append(f"{rc['failing_plans']} monthly sponsorships (${rc['failing_monthly']:,.0f}/month) are failing.")
    return {"checks": checks, "blocked": blocked}


NARRATE_SYSTEM = """You write the one-paragraph executive summary for a small charity's board pack.
Use only the numbers in the JSON you are given; do not calculate new ones or round differently.
Plain English, no jargon, 120-170 words. Lead with the overall picture, then the main risk, then the forecast range."""


def narrate(state: State) -> State:
    payload = {"revenue": state["metrics"]["revenue"], "revenue_vs_ly_pct": state["metrics"]["revenue_vs_ly_pct"],
               "revenue_vs_budget": state["metrics"]["revenue_vs_budget"], "issues": state["checks"],
               "forecast": state["forecast"]["windows"]}
    r = state["metrics"]
    w = state["forecast"]["windows"]

    def offline():
        return (f"Receipts to date are ${r['revenue']['actual']:,}, {r['revenue_vs_ly_pct']}% ahead of last year and "
                f"${r['revenue_vs_budget']:,} against budget. " + " ".join(state["checks"][:2]) +
                f" We expect ${w[30]['low']:,} to ${w[30]['high']:,} in the next 30 days and "
                f"${w[90]['low']:,} to ${w[90]['high']:,} over 90 days.")
    text = llm.complete("board_narrative", NARRATE_SYSTEM, json.dumps(payload), offline=offline, max_tokens=600)
    return {"narrative": text}


def render(state: State) -> State:
    m, f = state["metrics"], state["forecast"]
    md = [f"# Brightwater board view (as of {state['as_of']})", ""]
    if state.get("blocked"):
        md += ["**Report blocked:** " + "; ".join(c for c in state["checks"] if c.startswith("BLOCKING")), ""]
        return {"report": "\n".join(md)}
    md += ["## Summary", state.get("narrative", ""), "", "## Revenue year to date",
           "| Line | Actual | Budget | vs budget | Last year | vs last year |", "|---|---:|---:|---:|---:|---:|"]
    for l in m["lines"]:
        if l["line"].startswith("rev_"):
            md.append(f"| {l['line']} | ${l['actual']:,} | ${l['budget']:,} | ${l['vs_budget']:,} | "
                      f"${l['last_year']:,} | {l['vs_ly_pct']}% |")
    rv = m["revenue"]
    md.append(f"| **Total** | **${rv['actual']:,}** | ${rv['budget']:,} | ${m['revenue_vs_budget']:,} | "
              f"${rv['last_year']:,} | {m['revenue_vs_ly_pct']}% |")
    md += ["", "## Portfolios", "| Portfolio | YTD | Last year | Change | Change ex capital |", "|---|---:|---:|---:|---:|"]
    for p in m["portfolios"]:
        md.append(f"| {p['portfolio']} | ${p['ytd']:,} | ${p['last_year']:,} | {p['change_pct']}% | "
                  f"{p['change_ex_capital_pct']}% |")
    md += ["", "## Receipts forecast", "| Window | Low | Expected | High | Finance spreadsheet |", "|---|---:|---:|---:|---:|"]
    for k, w in f["windows"].items():
        fs = f"${w['finance_spreadsheet']:,}" if w["finance_spreadsheet"] else "-"
        md.append(f"| {k} days | ${w['low']:,} | ${w['expected']:,} | ${w['high']:,} | {fs} |")
    md += ["", "Expected = recurring giving + probability-weighted pipeline + last year's one-off giving in the same "
           f"window scaled by this year's growth excluding capital ({f['growth_ex_capital']}x).", "",
           "## Issues for the board"] + [f"- {c}" for c in state["checks"]]
    return {"report": "\n".join(md)}


def build_graph():
    g = StateGraph(State)
    for name, fn in [("fetch", fetch), ("analyse", analyse), ("forecast", forecast), ("check", check),
                     ("narrate", narrate), ("render", render)]:
        g.add_node(name, fn)
    g.set_entry_point("fetch")
    g.add_edge("fetch", "analyse")
    g.add_edge("analyse", "forecast")
    g.add_edge("forecast", "check")
    g.add_conditional_edges("check", lambda s: "render" if s.get("blocked") else "narrate",
                            {"render": "render", "narrate": "narrate"})
    g.add_edge("narrate", "render")
    g.add_edge("render", END)
    return g.compile()


def board_view(as_of: str | None = None) -> State:
    return build_graph().invoke({"as_of": as_of or str(config.AS_OF)})


if __name__ == "__main__":
    print(board_view()["report"])
