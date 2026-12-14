"""Week 6 demo D3: a LangGraph node where Claude chooses tools, at most three calls, enforced in code.

    python -m demos.w6_bounded_tools

A toy question over two tools, not the board view. Offline, a fixed choice stands in for Claude.
"""
import json
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from bw import config, db, llm

MAX_CALLS = 3
TOOLS = [
    {"name": "gifts_by_channel", "description": "Posted gift totals by channel for a year.",
     "input_schema": {"type": "object", "properties": {"year": {"type": "integer"}}, "required": ["year"]}},
    {"name": "gifts_by_fund", "description": "Posted gift totals by fund for a year.",
     "input_schema": {"type": "object", "properties": {"year": {"type": "integer"}}, "required": ["year"]}},
]


def run_tool(name: str, args: dict):
    col = {"gifts_by_channel": "channel", "gifts_by_fund": "fund"}[name]     # the code decides what each tool can do
    return db.query(f"select {col}, round(sum(amount)) total from gifts where status='posted' "
                    f"and extract(year from gift_date)=%s group by 1 order by 2 desc", (args["year"],))


class State(TypedDict, total=False):
    question: str
    calls: list
    answer: str


def fetch(state: State) -> State:                      # fixed step: no model involved
    return {"calls": []}


def choose_and_call(state: State) -> State:            # the one bounded decision
    calls = []
    if config.LLM_MODE != "live":
        for name in ("gifts_by_channel", "gifts_by_fund"):
            calls.append({"tool": name, "result": run_tool(name, {"year": 2026})})
        return {"calls": calls, "answer": "[OFFLINE STAND-IN] fixed choice of two tools"}
    messages = [{"role": "user", "content": state["question"]}]
    for _ in range(MAX_CALLS + 1):
        resp = llm.create("demo_bounded", max_tokens=1500, tools=TOOLS, messages=messages,
                          tool_choice={"type": "auto" if len(calls) < MAX_CALLS else "none"})
        messages.append({"role": "assistant", "content": resp.content})
        uses = [b for b in resp.content if b.type == "tool_use"]
        if resp.stop_reason != "tool_use" or not uses:
            break
        results = []
        for b in uses:
            if len(calls) >= MAX_CALLS:                 # the limit lives here, not in the prompt
                out = "limit reached; answer with what you have"
            else:
                out = run_tool(b.name, b.input)
                calls.append({"tool": b.name, "args": b.input, "result": out})
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out, default=str)})
        messages.append({"role": "user", "content": results})
    return {"calls": calls, "answer": "".join(b.text for b in resp.content if b.type == "text")}


def build():
    g = StateGraph(State)
    g.add_node("fetch", fetch)
    g.add_node("choose_and_call", choose_and_call)
    g.add_edge(START, "fetch")
    g.add_edge("fetch", "choose_and_call")
    g.add_edge("choose_and_call", END)
    return g.compile()


def main():
    out = build().invoke({"question": "Where did 2026 posted giving come from? Use at most three tool calls."})
    print(f"{len(out['calls'])} tool calls (limit {MAX_CALLS}):", [c["tool"] for c in out["calls"]])
    print(out["answer"])
    return out


if __name__ == "__main__":
    main()
