r"""Board view + 30/60/90-day forecast: a deterministic agent built with LangGraph.

The graph is fixed and code fetches and computes every number. Claude gets one bounded
decision: in the explain node it chooses which drill-down tools to call (at most 3) to explain
the variances the checks flagged. Then it writes the narrative from numbers the graph has
already computed and checked. That is the "deterministic agent" stage of the course spine.

    fetch -> analyse -> forecast -> check --ok--> explain -> narrate -> render
                                         \--blocked-----------------------> render

Every run is traced (bw/tracing.py): one span per node and per drill-down tool call.
The forecast method is in FORECAST_METHOD.md; tests/test_board_numbers.py pins the expected numbers.

    python -m week06_board_agent.board_agent            # prints the board view
Set FINANCE_MCP_URL (and MCP_TOKEN if the server needs one) to use a deployed MCP server;
otherwise it connects in-process.
"""
import asyncio
import calendar
import contextlib
import json
import os
from datetime import date, timedelta
from typing import TypedDict

from langgraph.graph import END, StateGraph
from mcp import Client

from bw import config, llm
from bw.tracing import Trace

MAX_DRILL_DOWNS = 3


class State(TypedDict, total=False):
    as_of: str
    data: dict
    metrics: dict
    forecast: dict
    checks: list
    blocked: bool
    explanation: dict
    narrative: str
    report: str


def _server():
    url = os.getenv("FINANCE_MCP_URL")
    if url:
        if os.getenv("MCP_TOKEN"):
            import httpx2
            from mcp.client.streamable_http import streamable_http_client
            return streamable_http_client(url, http_client=httpx2.AsyncClient(
                headers={"Authorization": f"Bearer {os.environ['MCP_TOKEN']}"}, timeout=30))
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


async def _drill_down_tools() -> list[dict]:
    """Drill-down tool definitions, read from the MCP server, in the Messages API format."""
    from week06_board_agent.finance_mcp_server import DRILL_DOWN_TOOLS
    async with Client(_server()) as c:
        return [{"name": t.name, "description": t.description, "input_schema": t.inputSchema}
                for t in (await c.list_tools()).tools if t.name in DRILL_DOWN_TOOLS]


def drill_down(name: str, args: dict):
    from week06_board_agent.finance_mcp_server import DRILL_DOWN_TOOLS
    if name not in DRILL_DOWN_TOOLS:
        raise ValueError(f"{name} is not a drill-down tool")
    return asyncio.run(_call_all({"r": (name, args)}))["r"]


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
    rev = [ln for ln in lines if ln.startswith("rev_")]
    # Sum unrounded line values, then round once: rounding each line first makes the total drift by a dollar or two.
    tot = {"actual": round(sum(_sum(d["actuals"], m, line=ln) for ln in rev)),
           "budget": round(sum(_sum(d["budget"], m, line=ln) for ln in rev)),
           "last_year": round(sum(_sum(d["actuals_ly"], m, line=ln) for ln in rev))}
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
                            revenue_vs_budget=tot["actual"] - tot["budget"], portfolios=ports)}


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
    as_of = date.fromisoformat(state["as_of"])
    latest = max((r["month"] for r in d["actuals"]), default=None)
    if not d["actuals"]:
        checks.append("BLOCKING: no actuals returned for the current year")
        blocked = True
    elif as_of.day == calendar.monthrange(as_of.year, as_of.month)[1] and latest[:7] < f"{as_of:%Y-%m}":
        checks.append(f"BLOCKING: the ledger has no actuals for {as_of:%B %Y} yet (month-end close not done), "
                      "so year-to-date figures would be understated")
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


EXPLAIN_SYSTEM = """You help a small charity's finance lead explain variances in the board pack.
You are given the variances the checks flagged and the headline numbers. You may call the drill-down tools
at most {max_calls} times in total, so pick the calls that best explain the largest variances.
Then write one or two sentences per variance saying what explains it, citing the tool results (amounts, dates,
funds). If the tools do not explain a variance, say so. Do not speculate beyond the data."""


def explain(state: State, trace: Trace | None = None) -> State:
    """The one bounded decision: Claude picks up to MAX_DRILL_DOWNS drill-down calls to explain variances."""
    variances = [c for c in state["checks"] if not c.startswith("BLOCKING")]
    if not variances:
        return {"explanation": {"text": "", "calls": []}}
    as_of = date.fromisoformat(state["as_of"])
    calls = []

    def run_tool(name, args):
        span = trace.span(f"drill_down:{name}", input=args) if trace else contextlib.nullcontext({})
        with span as s:
            try:
                out = drill_down(name, args)
            except Exception as e:
                out = {"error": str(e)}
            s["output"] = out
        calls.append({"tool": name, "args": args, "result": out})
        return out

    if config.LLM_MODE != "live":
        # Labelled stand-in: a fixed choice of drill-downs, so the tool path still runs without a key.
        lines = []
        for p in state["metrics"]["portfolios"]:
            if len(calls) < MAX_DRILL_DOWNS and p["change_pct"] is not None and p["change_pct"] < -15:
                top = run_tool("largest_gifts", {"year": as_of.year - 1, "through_month": as_of.month,
                                                 "portfolio": p["portfolio"], "limit": 3})
                cap = [g for g in top if isinstance(g, dict) and g.get("is_capital")] if isinstance(top, list) else []
                lines.append(f"{p['portfolio']}: " + (
                    f"last year's largest gift was a ${cap[0]['amount']:,.0f} capital gift on {cap[0]['gift_date']}."
                    if cap else "no single large gift explains the drop."))
        if any("capital gifts this year" in v for v in variances) and len(calls) < MAX_DRILL_DOWNS:
            funds = run_tool("receipts_breakdown", {"year": as_of.year, "by": "fund", "through_month": as_of.month})
            cap_total = sum(r.get("capital", 0) for r in funds) if isinstance(funds, list) else 0
            lines.append(f"Receipts by fund this year show ${cap_total:,.0f} of capital gifts.")
        return {"explanation": {"text": "[OFFLINE STAND-IN] " + " ".join(lines), "calls": calls}}

    tools = asyncio.run(_drill_down_tools())
    payload = {"as_of": state["as_of"], "variances": variances, "revenue": state["metrics"]["revenue"],
               "portfolios": state["metrics"]["portfolios"]}
    messages = [{"role": "user", "content": json.dumps(payload)}]
    for _ in range(MAX_DRILL_DOWNS + 1):
        resp = llm.create("board_explain", run_id=trace.id if trace else None, max_tokens=4000,
                          system=EXPLAIN_SYSTEM.format(max_calls=MAX_DRILL_DOWNS), tools=tools,
                          tool_choice={"type": "auto" if len(calls) < MAX_DRILL_DOWNS else "none"},
                          output_config={"effort": "low"}, messages=messages)
        messages.append({"role": "assistant", "content": resp.content})
        uses = [b for b in resp.content if b.type == "tool_use"]
        if resp.stop_reason != "tool_use" or not uses:
            break
        results = []
        for b in uses:
            if len(calls) >= MAX_DRILL_DOWNS:
                out, err = "drill-down limit reached; answer with what you have", True
            else:
                out = run_tool(b.name, b.input)
                err = isinstance(out, dict) and "error" in out
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out, default=str),
                            "is_error": err})
        messages.append({"role": "user", "content": results})
    text = "".join(b.text for b in resp.content if b.type == "text")
    return {"explanation": {"text": text, "calls": calls}}


NARRATE_SYSTEM = """You write the one-paragraph executive summary for a small charity's board pack.
Use only the numbers in the JSON you are given; do not calculate new ones or round differently.
Plain English, no jargon, 120-170 words. Lead with the overall picture, then the main risk, then the forecast range."""


def narrative_payload(state: State) -> dict:
    """Everything the narrator may use. The Week 8 accuracy eval checks the narrative against this."""
    return {"revenue": state["metrics"]["revenue"], "revenue_vs_ly_pct": state["metrics"]["revenue_vs_ly_pct"],
            "revenue_vs_budget": state["metrics"]["revenue_vs_budget"], "issues": state["checks"],
            "variance_explanations": (state.get("explanation") or {}).get("text", ""),
            "forecast": state["forecast"]["windows"]}


def narrate(state: State) -> State:
    payload = narrative_payload(state)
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
    ex = state.get("explanation") or {}
    if ex.get("text"):
        md += ["", "## What explains the variances", ex["text"], "",
               "Drill-downs used: " + "; ".join(f"{c['tool']}({json.dumps(c['args'])})" for c in ex["calls"])]
    return {"report": "\n".join(md)}


def _traced(name, fn, trace):
    def node(state):
        if trace is None:
            return fn(state)
        with trace.span(name, as_type="span", input=sorted(state)) as s:
            out = fn(state)
            s["output"] = {k: v for k, v in out.items() if k != "data"} if name != "render" else "report rendered"
        return out
    return node


def build_graph(trace: Trace | None = None):
    g = StateGraph(State)
    for name, fn in [("fetch", fetch), ("analyse", analyse), ("forecast", forecast), ("check", check),
                     ("explain", lambda s: explain(s, trace)), ("narrate", narrate), ("render", render)]:
        g.add_node(name, _traced(name, fn, trace))
    g.set_entry_point("fetch")
    g.add_edge("fetch", "analyse")
    g.add_edge("analyse", "forecast")
    g.add_edge("forecast", "check")
    g.add_conditional_edges("check", lambda s: "render" if s.get("blocked") else "explain",
                            {"render": "render", "explain": "explain"})
    g.add_edge("explain", "narrate")
    g.add_edge("narrate", "render")
    g.add_edge("render", END)
    return g.compile()


def board_view(as_of: str | None = None) -> State:
    as_of = as_of or str(config.AS_OF)
    trace = Trace("board_view", input={"as_of": as_of}, metadata={"mode": config.LLM_MODE})
    state = build_graph(trace).invoke({"as_of": as_of})
    trace.end(output={"blocked": state.get("blocked", False), "checks": state.get("checks"),
                      "drill_downs": [c["tool"] for c in (state.get("explanation") or {}).get("calls", [])]})
    return {**state, "trace": str(trace.path)}


if __name__ == "__main__":
    print(board_view()["report"])
