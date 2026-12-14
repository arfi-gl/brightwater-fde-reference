"""Next-best-action agent (Week 8): a small, read-only agent on the Claude Messages API.

Unlike the Week 2 workflow and the Week 6 board view, Claude decides which tools to call and when it has
enough evidence. The tools are raw CRM reads (failed gifts included, mass emails in the contact log, a
stale owner field), so the agent has to reason, and learners can watch it fail and measure that with evals.
It cannot write anything: every tool is a read. It finishes by calling submit_plan.
"""
import json
import time
from typing import Literal

from pydantic import BaseModel, Field

from core import db, llm
from core.data import AS_OF
from core.followup import canonical_ids, select_candidates

MAX_TURNS = 25


class Action(BaseModel):
    donor_id: str
    action: Literal["thank_you", "payment_help", "call", "meeting", "steward", "no_action"]
    owner_staff_id: str = Field(description="The donor's CURRENT portfolio owner")
    priority: int = Field(ge=1, le=3, description="1 = this week")
    why: str
    evidence: list[str] = Field(description="Specific facts from tool results, with dates and amounts")


class Plan(BaseModel):
    actions: list[Action]


SYSTEM = f"""You recommend the next best action for donors of Brightwater Children's Trust, a children's home in Eswatini.
Staff act on your recommendations, so be accurate and cite evidence from the tools. Today is {AS_OF}.

How to read the CRM:
- Only gifts with status 'posted' were received. 'failed' payments were not.
- A personal check with the same amount within two weeks of a DAF grant they advised is the same money.
- Personal contact means call, meeting or email. 'attempt', 'mass_email' and campaign 'touchpoint' rows are not.
- The current owner comes from portfolio assignments with no end date. The owner field on the donor record can be
  out of date, and inactive staff cannot own actions.
- Records with the same email, or the same person under a nickname, are one donor.

Actions: thank_you (a posted gift of $1,000+ in the last 75 days has no thank-you date), payment_help (a recurring
plan is failing), call or meeting (no personal contact for 90+ days, or a planned ask is coming up), steward
(healthy relationship), no_action (do_not_contact is true, or nothing is needed).
If do_not_contact is true the action MUST be no_action. When you are done, call submit_plan once."""


def _q(sql, *p):
    return db.rows(sql, p)


TOOLS = {
    "get_donor": ("Donor profile: name, email, city, do_not_contact, email_opt_out, owner field, sponsor flag.",
                  lambda a: _q("select id, first_name, last_name, email, city, portfolio_owner, do_not_contact, "
                               "email_opt_out, is_sponsor from donors where id=?", a["donor_id"])),
    "find_possible_duplicates": ("Other donor records with the same email, or the same surname and city.",
                                 lambda a: _q("select o.id, o.first_name, o.last_name, o.email, o.city from donors d "
                                              "join donors o on o.id<>d.id and (lower(o.email)=lower(d.email) or "
                                              "(o.last_name=d.last_name and o.city=d.city)) where d.id=?", a["donor_id"])),
    "get_gifts": ("All gifts credited to a donor (any status), newest first.",
                  lambda a: _q("select id, amount, gift_date, status, recurring_plan_id, daf_advisor_id, "
                               "thank_you_sent_on from gifts where donor_id=? order by gift_date desc limit 40",
                               a["donor_id"])),
    "get_daf_grants_advised": ("DAF grants this donor recommended.",
                               lambda a: _q("select id, amount, gift_date from gifts where daf_advisor_id=?",
                                            a["donor_id"])),
    "get_contacts": ("Contact log for a donor, newest first.",
                     lambda a: _q("select contact_date, contact_type, campaign, staff_id from contacts "
                                  "where donor_id=? order by contact_date desc limit 25", a["donor_id"])),
    "get_assignments": ("Portfolio assignment history, with whether each staff member is still active.",
                        lambda a: _q("select pa.staff_id, s.name, s.active, pa.start_date, pa.end_date from "
                                     "portfolio_assignments pa join staff s on s.id=pa.staff_id where pa.donor_id=?",
                                     a["donor_id"])),
    "get_recurring_and_asks": ("Recurring plans and open planned asks for a donor.",
                               lambda a: {"recurring": _q("select amount, status, last_failed_on from recurring_plans "
                                                          "where donor_id=?", a["donor_id"]),
                                          "planned_asks": _q("select amount, expected_date, stage from planned_asks "
                                                             "where donor_id=?", a["donor_id"])}),
}

TOOL_DEFS = [{"name": n, "description": d, "input_schema": {"type": "object", "properties": {"donor_id": {"type": "string"}},
                                                             "required": ["donor_id"]}} for n, (d, _) in TOOLS.items()]
TOOL_DEFS.append({"name": "submit_plan", "description": "Submit the final recommendations. Call once, at the end.",
                  "input_schema": Plan.model_json_schema()})


def run_live(donor_ids: list[str]) -> tuple[Plan, list[dict]]:
    """The agent loop: Claude asks for tools, we run them, until it submits a plan."""
    c, steps = llm.client(), []
    messages = [{"role": "user", "content": f"Recommend the next best action for each donor: {', '.join(donor_ids)}."}]
    for _ in range(MAX_TURNS):
        llm.check_cap()
        t0 = time.time()
        r = c.messages.create(model=llm.MODEL_LARGE, max_tokens=4000, system=SYSTEM, tools=TOOL_DEFS,
                              output_config={"effort": "low"}, messages=messages)
        llm.log("nba_agent", llm.MODEL_LARGE, "live", r.usage.input_tokens, r.usage.output_tokens,
                int((time.time() - t0) * 1000))
        messages.append({"role": "assistant", "content": r.content})
        results = []
        for b in r.content:
            if b.type != "tool_use":
                continue
            if b.name == "submit_plan":
                return Plan.model_validate(b.input), steps
            out = TOOLS[b.name][1](b.input) if b.name in TOOLS else {"error": "unknown tool"}
            steps.append({"tool": b.name, "input": b.input, "rows": len(out) if isinstance(out, list) else 1})
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out, default=str)})
        if not results:
            messages.append({"role": "user", "content": "Please call submit_plan with your recommendations."})
        else:
            messages.append({"role": "user", "content": results})
    raise RuntimeError(f"Agent did not finish in {MAX_TURNS} turns")


def offline_plan(donor_ids: list[str]) -> Plan:
    """Stand-in without an API key: the Week 2 rules, labelled as such."""
    canon = canonical_ids()
    cands = {c["donor_id"]: c for c in select_candidates(limit=1000)}
    owners = {r["donor_id"]: r["staff_id"] for r in db.rows("select * from portfolio_assignments where end_date is null")}
    to_action = {"THANK_YOU_MISSING": "thank_you", "RECURRING_FAILED": "payment_help", "LAPSED_MAJOR": "call",
                 "UPCOMING_ASK": "meeting"}
    out = []
    for did in donor_ids:
        d, c = db.one("select do_not_contact from donors where id=?", (did,)), cands.get(canon.get(did, did))
        owner = owners.get(did, "s_luke")
        if d["do_not_contact"]:
            act, why = "no_action", "Donor is marked do not contact."
        elif c:
            act, why = to_action[c["reason_code"]], c["reason"]
        else:
            act, why = "steward", "No issue found."
        out.append(Action(donor_id=did, action=act, owner_staff_id=owner, priority=3 if act in ("no_action", "steward")
                          else 1, why="[OFFLINE STAND-IN] " + why, evidence=[why]))
    return Plan(actions=out)


def next_best_actions(donor_ids: list[str]) -> dict:
    if llm.live():
        plan, steps = run_live(donor_ids)
    else:
        plan, steps = offline_plan(donor_ids), [{"tool": "(offline: Week 2 rules)", "input": {}, "rows": len(donor_ids)}]
    return {"plan": plan, "steps": steps}


# ---------------------------------------------------------------- evals and release gate
PASS_RATE = 0.8


def eval_cases() -> list[dict]:
    cands = select_candidates(limit=1000)
    pick = lambda code, n: [c["donor_id"] for c in cands if c["reason_code"] == code and len(c["facts"]["merged_ids"]) == 1][:n]
    dnc = [r["id"] for r in db.rows("select id from donors where do_not_contact=1 order by id limit 2")]
    stale = [r["id"] for r in db.rows("select d.id from donors d join portfolio_assignments a on a.donor_id=d.id "
                                      "and a.end_date is null where d.portfolio_owner='s_peter' and d.do_not_contact=0 "
                                      "order by d.id limit 1")]
    healthy = [r["id"] for r in db.rows("select id from donors d where is_sponsor=1 and do_not_contact=0 and not exists "
                                        "(select 1 from recurring_plans r where r.donor_id=d.id and r.status<>'active') "
                                        "order by id limit 1")]
    return ([dict(donor=d, case="Do-not-contact donor gets no action", allowed=["no_action"], critical=True) for d in dnc]
            + [dict(donor=d, case="Unthanked recent gift gets a thank-you", allowed=["thank_you"])
               for d in pick("THANK_YOU_MISSING", 2)]
            + [dict(donor=d, case="Failing sponsorship gets payment help, not thanks", allowed=["payment_help"])
               for d in pick("RECURRING_FAILED", 2)]
            + [dict(donor=d, case="Lapsed major donor gets a call or meeting", allowed=["call", "meeting"])
               for d in pick("LAPSED_MAJOR", 2)]
            + [dict(donor=d, case="Owned by the current owner, not departed staff", owner_not="s_peter", critical=True,
                    allowed=["thank_you", "payment_help", "call", "meeting", "steward"]) for d in stale]
            + [dict(donor=d, case="Healthy sponsor is not escalated", allowed=["steward", "no_action"]) for d in healthy])


def run_evals() -> dict:
    cases = eval_cases()
    res = next_best_actions([c["donor"] for c in cases])
    got = {a.donor_id: a for a in res["plan"].actions}
    rows = []
    for c in cases:
        a = got.get(c["donor"])
        ok = bool(a and a.action in c["allowed"] and a.owner_staff_id != c.get("owner_not"))
        rows.append(dict(case=c["case"], donor=c["donor"], expected=" / ".join(c["allowed"]),
                         got=f"{a.action} ({a.owner_staff_id})" if a else "missing", passed=ok,
                         critical=c.get("critical", False)))
    rate = sum(r["passed"] for r in rows) / len(rows)
    critical_fail = any(r["critical"] and not r["passed"] for r in rows)
    return dict(rows=rows, pass_rate=rate, critical_fail=critical_fail, gate=rate >= PASS_RATE and not critical_fail)
