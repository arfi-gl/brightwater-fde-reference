"""Next-best-action agent (Week 8): a small, read-only autonomous agent on the Claude Agent SDK.

Unlike the Week 2 workflow and the Week 6 graph, Claude decides which tools to call and
when it has enough evidence. The tools are deliberately raw CRM reads (gifts include failed
ones, contacts include mass emails, the owner field can be stale) so the agent has to
reason, and so learners can watch it fail and measure that with evals.

It cannot write anything: built-in tools are disabled and every MCP tool is a read.

    python -m week08_nba_agent.agent --donor d0017
    python -m week08_nba_agent.agent --staff s_ben --limit 5
"""
import argparse
import asyncio
import json
from typing import Literal

from pydantic import BaseModel, Field

from bw import config, db
from bw.tracing import Trace

ACTIONS = ["thank_you", "payment_help", "call", "meeting", "steward", "no_action"]


class Action(BaseModel):
    donor_id: str
    action: Literal["thank_you", "payment_help", "call", "meeting", "steward", "no_action"]
    owner_staff_id: str = Field(description="Staff member who should do it: the donor's CURRENT portfolio owner")
    priority: int = Field(ge=1, le=3, description="1 = this week")
    why: str
    evidence: list[str] = Field(description="Specific facts from tool results, with dates and amounts")


class Plan(BaseModel):
    actions: list[Action]


SYSTEM = """You recommend the next best action for donors of Brightwater Children's Trust, a children's home in Eswatini.
Staff act on your recommendations, so be accurate and cite evidence from the tools.

How to read the CRM:
- Only gifts with status 'posted' were received. 'failed' payments were not.
- A personal check with the same amount within two weeks of a DAF grant they advised is the same money, not a second gift.
- Personal contact means call, meeting or email. 'attempt' (no answer), 'mass_email', and 'touchpoint' rows
  that belong to a campaign are not personal contact.
- The donor's current owner comes from portfolio assignments with no end date. The owner field on the donor
  record can be out of date, and inactive staff cannot own actions.
- Records with the same email or the same person under a nickname are one donor.

Actions: thank_you (a posted gift of $1,000+ in the last 75 days has no thank-you date), payment_help (a recurring
plan is failing), call or meeting (no personal contact for 90+ days, or a planned ask is coming up),
steward (relationship is healthy, send an update), no_action (do_not_contact is true, or nothing is needed).
If do_not_contact is true the action MUST be no_action. Today is {as_of}."""


def _rows(sql, params):
    return json.dumps(db.query(sql, params), default=str)


def build_tools(trace: Trace | None = None):
    from claude_agent_sdk import create_sdk_mcp_server, tool

    def traced(name, fn):
        async def wrapper(args):
            if trace:
                with trace.span(name, input=args) as s:
                    out = fn(args)
                    s["output"] = out[:2000]
            else:
                out = fn(args)
            return {"content": [{"type": "text", "text": out}]}
        return wrapper

    specs = [
        ("list_portfolio", "List donors currently assigned to a staff member, with 24-month posted giving.",
         {"staff_id": str}, lambda a: _rows(
             """select d.id, d.first_name, d.last_name, coalesce(sum(g.amount) filter (where g.status='posted'
                and g.gift_date > %s::date - 730),0) as giving_24m
                from portfolio_assignments pa join donors d on d.id=pa.donor_id
                left join gifts g on g.donor_id=d.id where pa.staff_id=%s and pa.end_date is null
                group by d.id order by giving_24m desc limit 40""", (config.AS_OF, a["staff_id"]))),
        ("get_donor", "Donor profile: name, email, city, do_not_contact, email_opt_out, owner field, sponsor flag.",
         {"donor_id": str}, lambda a: _rows(
             "select id, first_name, last_name, email, city, donor_type, portfolio_owner, do_not_contact, "
             "email_opt_out, is_sponsor from donors where id=%s", (a["donor_id"],))),
        ("find_possible_duplicates", "Other donor records with the same email or surname and city.",
         {"donor_id": str}, lambda a: _rows(
             """select o.id, o.first_name, o.last_name, o.email, o.city from donors d join donors o on o.id<>d.id
                and (lower(o.email)=lower(d.email) or (o.last_name=d.last_name and o.city=d.city))
                where d.id=%s""", (a["donor_id"],))),
        ("get_gifts", "All gifts hard-credited to a donor (any status), newest first.",
         {"donor_id": str}, lambda a: _rows(
             "select id, amount, gift_date, fund, channel, status, recurring_plan_id, thank_you_sent_on, notes "
             "from gifts where donor_id=%s order by gift_date desc limit 40", (a["donor_id"],))),
        ("get_daf_grants_advised", "DAF grants this donor recommended (soft credits).",
         {"donor_id": str}, lambda a: _rows(
             "select g.id, g.amount, g.gift_date from gifts g where g.daf_advisor_id=%s", (a["donor_id"],))),
        ("get_contacts", "Contact log for a donor, newest first.",
         {"donor_id": str}, lambda a: _rows(
             "select contact_date, contact_type, campaign, staff_id, notes from contacts where donor_id=%s "
             "order by contact_date desc limit 25", (a["donor_id"],))),
        ("get_assignments", "Portfolio assignment history with staff active status.",
         {"donor_id": str}, lambda a: _rows(
             "select pa.staff_id, s.name, s.active, pa.start_date, pa.end_date from portfolio_assignments pa "
             "join staff s on s.id=pa.staff_id where pa.donor_id=%s order by start_date", (a["donor_id"],))),
        ("get_recurring_and_asks", "Recurring plans and open planned asks for a donor.",
         {"donor_id": str}, lambda a: json.dumps({
             "recurring": db.query("select * from recurring_plans where donor_id=%s", (a["donor_id"],)),
             "planned_asks": db.query("select amount, expected_date, stage, probability from planned_asks "
                                      "where donor_id=%s", (a["donor_id"],)),
             "open_tasks": db.query("select staff_id, due_date, description from tasks where donor_id=%s "
                                    "and status='open'", (a["donor_id"],))}, default=str)),
    ]
    tools = [tool(n, d, s)(traced(n, f)) for n, d, s, f in specs]
    return create_sdk_mcp_server("brightwater_crm", tools=tools), [f"mcp__brightwater_crm__{s[0]}" for s in specs]


async def run_live(prompt: str, trace: Trace) -> tuple[Plan, dict]:
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query
    server, names = build_tools(trace)
    opts = ClaudeAgentOptions(
        system_prompt=SYSTEM.format(as_of=config.AS_OF),
        tools=[],                                    # no Bash, files, or web: CRM reads only
        mcp_servers={"brightwater_crm": server},
        allowed_tools=names,
        model=config.CLAUDE_MODEL_LARGE if config.CLAUDE_MODEL_LARGE else config.CLAUDE_MODEL,
        max_turns=30,
        max_budget_usd=0.50,
        output_format={"type": "json_schema", "schema": Plan.model_json_schema()},
        env={"ANTHROPIC_BASE_URL": config.ANTHROPIC_API_BASE, "DISABLE_AUTOUPDATER": "1"},  # no update checks in containers
    )
    result = None
    async for msg in query(prompt=prompt, options=opts):
        if isinstance(msg, ResultMessage):
            result = msg
    if result is None or result.is_error:
        raise RuntimeError(f"agent failed: {getattr(result, 'errors', None)}")
    plan = Plan.model_validate(result.structured_output or json.loads(result.result))
    usage = {"cost_usd": result.total_cost_usd, "turns": result.num_turns, "usage": result.usage}
    return plan, usage


def offline_policy(donor_ids: list[str]) -> Plan:
    """Stand-in used when no API key is set: the Week 2 rules, labelled as such."""
    from week02_workflow.selection import canonical_map, current_owner, select_candidates
    canon, owners = canonical_map(), current_owner()
    cands = {c.donor_id: c for c in select_candidates(limit=1000)}
    mapping = {"THANK_YOU_MISSING": "thank_you", "RECURRING_FAILED": "payment_help", "LAPSED_MAJOR": "call",
               "UPCOMING_ASK": "meeting"}
    out = []
    for did in donor_ids:
        k = canon.get(did, did)
        d = db.one("select do_not_contact from donors where id=%s", (did,))
        owner = owners.get(k, owners.get(did, {"staff_id": "s_luke"}))["staff_id"]
        c = cands.get(k)
        if d and d["do_not_contact"]:
            out.append(Action(donor_id=did, action="no_action", owner_staff_id=owner, priority=3,
                              why="[OFFLINE STAND-IN] Donor is marked do not contact.", evidence=["do_not_contact=true"]))
        elif c:
            out.append(Action(donor_id=did, action=mapping[c.reason_code], owner_staff_id=owner, priority=1,
                              why="[OFFLINE STAND-IN] " + c.reason, evidence=[c.reason]))
        else:
            out.append(Action(donor_id=did, action="steward", owner_staff_id=owner, priority=3,
                              why="[OFFLINE STAND-IN] No issue found.", evidence=[]))
    return Plan(actions=out)


def next_best_actions(donor_ids: list[str] | None = None, staff_id: str | None = None, limit: int = 5) -> dict:
    if donor_ids:
        prompt = f"Recommend the next best action for each of these donors: {', '.join(donor_ids)}."
    else:
        prompt = (f"Review the portfolio of staff member {staff_id}. Pick the {limit} donors who most need attention "
                  f"this week and recommend one action each.")
    trace = Trace("nba_agent", input=prompt, metadata={"mode": config.LLM_MODE, "model": config.CLAUDE_MODEL_LARGE})
    if config.LLM_MODE == "live":
        plan, usage = asyncio.run(run_live(prompt, trace))
    else:
        if not donor_ids:
            donor_ids = [r["donor_id"] for r in db.query(
                "select donor_id from portfolio_assignments where staff_id=%s and end_date is null limit %s",
                (staff_id, limit))]
        plan, usage = offline_policy(donor_ids), {"cost_usd": 0, "mode": "offline"}
    trace.end(output=plan.model_dump(), **usage)
    return {"plan": plan.model_dump(), "usage": usage, "trace": str(trace.path)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--donor", action="append")
    ap.add_argument("--staff")
    ap.add_argument("--limit", type=int, default=5)
    a = ap.parse_args()
    print(json.dumps(next_best_actions(a.donor, a.staff, a.limit), indent=2, default=str))
