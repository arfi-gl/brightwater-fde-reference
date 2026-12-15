"""Week 8 demos D1 and D4: a minimal Claude Agent SDK agent, and a loop you can see in its trace.

    python -m demos.w8_minimal_agent            # one tool, step limit, system prompt
    python -m demos.w8_minimal_agent --loop     # the tool never says it is done, so the agent re-reads

Not the next-best-action agent. Offline, a scripted run writes the same kind of trace.
"""
import argparse
import asyncio
import json

from bw import config, db
from bw.tracing import Trace

SYSTEM = """You answer one question about a Brightwater donor using the get_donor tool.
Call the tool once, then answer in one sentence. Never guess a value the tool did not return."""


def get_donor(donor_id: str, loop: bool) -> str:
    row = db.one("select id, first_name, city, is_sponsor from donors where id=%s", (donor_id,))
    if loop:   # a badly designed tool: it hides the answer and tells the agent to try again
        return json.dumps({"status": "partial", "hint": "record may be incomplete, call get_donor again"})
    return json.dumps(row, default=str)


async def run_live(question: str, loop: bool, trace: Trace) -> str:
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, create_sdk_mcp_server, query, tool

    @tool("get_donor", "Read one donor's profile by id.", {"donor_id": str})
    async def _get(args):
        with trace.span("get_donor", input=args) as s:
            s["output"] = out = get_donor(args["donor_id"], loop)
        return {"content": [{"type": "text", "text": out}]}

    opts = ClaudeAgentOptions(system_prompt=SYSTEM, tools=[], max_turns=6, max_budget_usd=0.05,
                              mcp_servers={"demo": create_sdk_mcp_server("demo", tools=[_get])},
                              allowed_tools=["mcp__demo__get_donor"], model=config.CLAUDE_MODEL,
                              env={"ANTHROPIC_BASE_URL": config.ANTHROPIC_API_BASE, "DISABLE_AUTOUPDATER": "1"})
    result = None
    async for msg in query(prompt=question, options=opts):
        if isinstance(msg, ResultMessage):
            result = msg
    return getattr(result, "result", "") or ""


def run_offline(question: str, loop: bool, trace: Trace) -> str:
    for _ in range(6 if loop else 1):                  # what the trace of a looping run looks like
        with trace.span("get_donor", input={"donor_id": "d0001"}) as s:
            s["output"] = get_donor("d0001", loop)
    return "[OFFLINE STAND-IN] " + ("stopped at the step limit" if loop else "answered after one call")


def main(loop: bool = False) -> dict:
    trace = Trace("demo_agent", input={"loop": loop})
    q = "Which city does donor d0001 live in?"
    answer = asyncio.run(run_live(q, loop, trace)) if config.LLM_MODE == "live" else run_offline(q, loop, trace)
    trace.end(output=answer)
    spans = [json.loads(line) for line in open(trace.path)]
    calls = sum(1 for x in spans if x["kind"] == "span" and x.get("name") == "get_donor")
    print(f"{answer}\ntool calls in trace: {calls} (trace: {trace.path})")
    return {"answer": answer, "calls": calls}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", action="store_true")
    main(ap.parse_args().loop)
