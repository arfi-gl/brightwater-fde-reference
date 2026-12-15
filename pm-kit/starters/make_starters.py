"""Build the PM learner starter flows from the reference flows (no Langflow needed).

    python pm-kit/starters/make_starters.py

Week 2 starter: the reference's fixed-step layout, but still running the vendor's query, parser and
prompt and temperature 0.9, with the check step's instructions left for the learner. So learners still
fix every graded defect; GL gives them the shape, not the answers.

Week 5 starter: the reference agent with its tools removed and its instructions left for the learner.
"""
import copy
import json
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
FLOWS = KIT / "flows"
OUT = Path(__file__).resolve().parent


def _load(name):
    return json.loads((FLOWS / name).read_text())


def _node(flow, pred):
    return next(n for n in flow["data"]["nodes"] if pred(n))


def _by_type(flow, t):
    return [n for n in flow["data"]["nodes"] if n["data"]["type"] == t]


def week2() -> dict:
    vendor = _load("w1_vendor_followup_assistant.json")
    flow = copy.deepcopy(_load("w2_followups_fixed_steps.json"))
    vendor_sql = _by_type(vendor, "SQLComponent")[0]["data"]["node"]["template"]["query"]["value"]
    vendor_prompt = _by_type(vendor, "Prompt Template")[0]["data"]["node"]["template"]["template"]["value"]
    _by_type(flow, "SQLComponent")[0]["data"]["node"]["template"]["query"]["value"] = vendor_sql

    vendor_parser = _by_type(vendor, "ParserComponent")[0]["data"]["node"]["template"]["pattern"]["value"]
    _by_type(flow, "ParserComponent")[0]["data"]["node"]["template"]["pattern"]["value"] = vendor_parser

    # wiring: Parser -> draft prompt -> draft model -> check prompt -> check model -> final prompt -> chat
    edges = flow["data"]["edges"]
    tmpl = lambda node_id: _node(flow, lambda n: n["id"] == node_id)["data"]["node"]["template"]
    draft_prompt = next(e["target"] for e in edges if e["data"]["targetHandle"].get("fieldName") == "question")
    draft_model = next(e["target"] for e in edges if e["source"] == draft_prompt)
    check_prompt = next(e["target"] for e in edges if e["source"] == draft_model
                        and "{check}" not in tmpl(e["target"])["template"]["value"])
    tmpl(draft_prompt)["template"]["value"] = vendor_prompt          # same {question} and {donors} variables
    tmpl(draft_model)["temperature"]["value"] = 0.9                  # as the vendor left it
    tmpl(check_prompt)["template"]["value"] = (
        "TODO (Week 2): write the check step. It reads every draft against the facts and, for each draft,\n"
        "says PASS or lists the problems. It never rewrites a letter.\n\n"
        "The only true facts:\n{donors}\n\nDrafts:\n{drafts}\n")
    flow["name"] = "Week 2 starter: donor follow-ups as fixed steps"
    flow["description"] = ("Your starting point for Week 2. The vendor's query, parser and prompt now sit inside fixed "
                           "steps, and a check step waits for its instructions. Fix the defects you logged in "
                           "Week 1, write the check step, then run GL's 10 cases.")
    return flow


def week5() -> dict:
    flow = copy.deepcopy(_load("w5_followup_agent.json"))
    tools = {n["id"] for n in _by_type(flow, "SQLComponent")}
    flow["data"]["nodes"] = [n for n in flow["data"]["nodes"] if n["id"] not in tools]
    flow["data"]["edges"] = [e for e in flow["data"]["edges"] if e["source"] not in tools and e["target"] not in tools]
    agent = _by_type(flow, "Agent")[0]["data"]["node"]["template"]
    agent["system_prompt"]["value"] = (
        "TODO (Week 5): write the agent's instructions: who it helps, what it may and may not do, which rules\n"
        "it must follow, and that staff approve every draft. Today is 30 November 2026.")
    flow["name"] = "Week 5 starter: donor follow-up agent"
    flow["description"] = ("Your starting point for Week 5 Part A: an agent with a model and a chat, but no tools "
                           "and no instructions yet. Add a read tool and a write tool using the flow_reader "
                           "login, write its instructions, then run GL's 10 cases.")
    return flow


def main():
    for name, build in (("w2_starter_fixed_steps.json", week2), ("w5_starter_agent.json", week5)):
        (OUT / name).write_text(json.dumps(build(), indent=2) + "\n")
        print("wrote", OUT / name)


if __name__ == "__main__":
    main()
