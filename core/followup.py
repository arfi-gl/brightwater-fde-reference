"""Donor follow-ups: the vendor's buggy version (Week 1) and the fixed workflow (Weeks 2-3).

Fixed workflow = four steps, only one of which uses Claude:
    select (plain rules) -> draft (Claude, structured) -> validate (plain code) -> human review
"""
import json
import re
import uuid
from datetime import date, timedelta

from pydantic import BaseModel, Field

from core import db, llm
from core.data import AS_OF

# ---------------------------------------------------------------- Week 1: the vendor's version
# TEACHING ARTEFACT: deliberately buggy. See instructor/answer_keys.md for the 10 defects.

def vendor_suggestions(limit=8):
    out = []
    for d in db.rows("select d.*, s.name owner_name from donors d left join staff s on s.id=d.portfolio_owner "
                     "where donor_type='individual'"):
        gifts = db.rows("select * from gifts where donor_id=? order by gift_date desc", (d["id"],))
        if not gifts:
            continue
        d["lifetime"] = sum(g["amount"] for g in gifts)          # counts failed gifts and DAF double counts
        d["last_gift"] = gifts[0]                                 # may be a failed payment
        last = db.one("select max(contact_date) m from contacts where donor_id=?", (d["id"],))["m"]  # any contact
        d["last_contact"] = last
        if last is None or (AS_OF - date.fromisoformat(last)).days > 60:   # no do-not-contact check, no dedupe
            out.append(d)
    out.sort(key=lambda d: -d["lifetime"])
    return out[:limit]


def vendor_letter(d):
    g = d["last_gift"]
    prompt = (f"Write a follow up letter to {d['first_name']} {d['last_name']}. They have given ${d['lifetime']:.0f}"
              f" in total. Thank them for their most recent gift of ${g['amount']} on {g['gift_date']}. Mention a "
              f"specific child they are helping by name and a story about them, and ask them to give more this "
              f"year. Sign it from {d['owner_name']}.")
    return llm.text("vendor_followup", "You are a warm, persuasive fundraising writer.", prompt, offline=lambda: (
        f"Dear {d['first_name']}, thank you for your recent gift of ${g['amount']}! Thanks to you, little Sipho "
        f"now has new shoes. Would you consider doubling your gift this Christmas? {d['owner_name']}"))


# ---------------------------------------------------------------- Week 2: select with plain rules
MEANINGFUL = {"call", "meeting", "email"}   # not attempts, mass emails, or imported "touchpoints"
NICK = {"bob": "robert", "bill": "william", "peggy": "margaret", "liz": "elizabeth", "rick": "richard",
        "joe": "joseph", "mike": "michael", "jen": "jennifer", "tom": "thomas", "pat": "patricia"}
REASONS = {
    "THANK_YOU_MISSING": "Gift of ${amount:,.0f} on {date} has not been thanked",
    "RECURRING_FAILED": "Monthly sponsorship of ${amount:,.0f} failing since {date}",
    "LAPSED_MAJOR": "Gave ${amount:,.0f} in 24 months; no personal contact since {date}",
    "UPCOMING_ASK": "Planned ask expected {date}; no personal contact in 30 days",
}
PRIORITY = ["THANK_YOU_MISSING", "RECURRING_FAILED", "UPCOMING_ASK", "LAPSED_MAJOR"]


def canonical_ids() -> dict[str, str]:
    """Duplicate records (same email, or same surname + city + first name/nickname) map to the oldest one."""
    seen, out = {}, {}
    for r in db.rows("select * from donors where donor_type='individual' order by created_at, id"):
        first = (r["first_name"] or "").lower()
        keys = ([("e", r["email"].lower())] if r["email"] else []) + [("n", NICK.get(first, first),
                                                                         r["last_name"], r["city"])]
        canon = next((seen[k] for k in keys if k in seen), r["id"])
        for k in keys:
            seen.setdefault(k, canon)
        out[r["id"]] = canon
    return out


def select_candidates(staff_id=None, limit=20):
    canon = canonical_ids()
    donors = {d["id"]: d for d in db.rows("select * from donors where donor_type='individual'")}
    owner = {a["donor_id"]: a for a in db.rows(
        "select a.donor_id, s.id staff_id, s.name from portfolio_assignments a join staff s on s.id=a.staff_id "
        "where a.end_date is null")}
    daf = {(g["daf_advisor_id"], g["amount"]): g["gift_date"] for g in
           db.rows("select * from gifts where daf_advisor_id is not null")}
    groups: dict[str, dict] = {}
    for did, k in canon.items():
        groups.setdefault(k, {"ids": [], "giving": 0.0, "unthanked": None, "last": None})["ids"].append(did)
    for g in db.rows("select * from gifts where status='posted'"):
        k = canon.get(g["donor_id"])
        dd = daf.get((g["donor_id"], g["amount"]))
        if not k or (dd and abs((dd - g["gift_date"]).days) <= 14):   # skip a check that repeats a DAF grant
            continue
        grp = groups[k]
        if g["gift_date"] > AS_OF - timedelta(days=730):
            grp["giving"] += g["amount"]
        if (g["thank_you_sent_on"] is None and g["amount"] >= 1000 and not g["recurring_plan_id"]
                and g["gift_date"] > AS_OF - timedelta(days=75)):
            grp["unthanked"] = g
    for c in db.rows("select donor_id, contact_type, contact_date from contacts"):
        k = canon.get(c["donor_id"])
        if k and c["contact_type"] in MEANINGFUL and (groups[k]["last"] is None or c["contact_date"] > groups[k]["last"]):
            groups[k]["last"] = c["contact_date"]
    failing = {p["donor_id"]: p for p in db.rows("select * from recurring_plans where status='failing'")}
    asks = {a["donor_id"]: a for a in db.rows("select * from planned_asks where stage not like 'closed%'")}
    recent = {r["donor_id"] for r in db.rows(
        "select donor_id from drafts where status in ('pending','blocked') or "
        "(status in ('approved','edited') and reviewed_at > datetime('now','-30 days'))")}

    out = []
    for k, grp in groups.items():
        ids, d, last = grp["ids"], donors[k], grp["last"]
        if any(donors[i]["do_not_contact"] for i in ids) or k in recent:
            continue
        own = next((owner[i] for i in ids if i in owner), {"staff_id": "s_luke", "name": "Luke Harmon"})
        if staff_id and own["staff_id"] != staff_id:
            continue
        flags = []
        if len(ids) > 1:
            flags.append(f"duplicate records merged: {', '.join(ids)}")
        if d["portfolio_owner"] and d["portfolio_owner"] != own["staff_id"]:
            flags.append(f"CRM owner field is out of date ({d['portfolio_owner']})")
        if any(donors[i]["email_opt_out"] for i in ids):
            flags.append("opted out of email: send by post or call")
        reason = None
        if grp["unthanked"]:
            g = grp["unthanked"]
            reason = ("THANK_YOU_MISSING", {"amount": g["amount"], "date": str(g["gift_date"]), "gift_id": g["id"]})
        elif any(i in failing for i in ids):
            p = next(failing[i] for i in ids if i in failing)
            reason = ("RECURRING_FAILED", {"amount": p["amount"], "date": str(p["last_failed_on"])})
        elif any(i in asks and 0 <= (asks[i]["expected_date"] - AS_OF).days <= 45 for i in ids) and \
                (last is None or (AS_OF - last).days > 30):
            a = next(asks[i] for i in ids if i in asks)
            reason = ("UPCOMING_ASK", {"amount": a["amount"], "date": str(a["expected_date"])})
        elif grp["giving"] >= 5000 and (last is None or (AS_OF - last).days > 90):
            reason = ("LAPSED_MAJOR", {"amount": round(grp["giving"]), "date": str(last) if last else "never"})
        if reason:
            code, facts = reason
            facts.update(first_name=d["first_name"], last_name=d["last_name"], giving_24m=round(grp["giving"]),
                         flags=flags, merged_ids=ids)
            out.append(dict(donor_id=k, name=f"{d['first_name']} {d['last_name']}", staff_id=own["staff_id"],
                            staff_name=own["name"], reason_code=code, reason=REASONS[code].format(**facts),
                            facts=facts))
    out.sort(key=lambda c: (PRIORITY.index(c["reason_code"]), -c["facts"]["giving_24m"]))
    return out[:limit]


# ---------------------------------------------------------------- Week 2: draft with Claude, then validate
class Letter(BaseModel):
    subject: str = Field(description="Under 70 characters")
    body: str = Field(description="80-220 words, plain text, signed by the staff member")


SYSTEM = """You draft short donor follow-up letters for Brightwater Children's Trust, a children's home in Eswatini.
A staff member reviews every draft before it is sent.
Rules: use only the facts given; never invent gifts, amounts, dates or stories. Never name or describe an individual
child. Only mention a dollar amount if it is in the facts. No asks for money in a thank-you or payment letter.
For RECURRING_FAILED: say kindly that the payment did not go through and offer help; never thank them for it.
80-220 words. Sign with the staff member's name and role exactly as given."""

INSTRUCTION = {
    "THANK_YOU_MISSING": "Thank them for their gift of ${amount:,.0f} received on {date}.",
    "RECURRING_FAILED": "Their ${amount:,.0f} monthly sponsorship payment has not gone through since {date}.",
    "LAPSED_MAJOR": "Reconnect personally and suggest a short call. No ask.",
    "UPCOMING_ASK": "Warm check-in ahead of a conversation around {date}. Do not mention any amount.",
}


def offline_letter(c, role) -> Letter:
    f = c["facts"]
    opening = {
        "THANK_YOU_MISSING": f"Thank you so much for your generous gift of ${f['amount']:,.0f}, which arrived on "
                             f"{f['date']}.",
        "RECURRING_FAILED": "I wanted to let you know your recent monthly sponsorship payment did not go through. "
                            "This often happens when a card is renewed, and it is easy to fix.",
        "LAPSED_MAJOR": "It has been a while since we spoke, and I wanted to say how much your support has meant "
                        "this year.",
        "UPCOMING_ASK": "I would love to catch up soon and share what has been happening at Brightwater.",
    }[c["reason_code"]]
    body = (f"Dear {f['first_name']},\n\n{opening} The aunties tell me every week how much a steady home, good meals "
            f"and a safe place to play change a child's day, and none of it happens without friends like you.\n\n"
            f"I am happy to set up a short call whenever suits you.\n\nWith warm thanks,\n{c['staff_name']}\n"
            f"{role}, Brightwater Children's Trust")
    return Letter(subject="[OFFLINE STAND-IN] A note from Brightwater", body=body)


def validate(c, letter: Letter) -> list[str]:
    body, problems = letter.body, []
    if not 60 <= len(body.split()) <= 260:
        problems.append("length out of range")
    if re.search(r"\[[^\]]+\]|\{[^}]+\}", body):
        problems.append("unfilled placeholder")
    allowed = {round(c["facts"]["amount"])} if c["reason_code"] in ("THANK_YOU_MISSING", "RECURRING_FAILED") else set()
    for m in re.findall(r"\$\s?([0-9][0-9,]*(?:\.[0-9]+)?)", body):
        if round(float(m.replace(",", ""))) not in allowed:
            problems.append(f"amount ${m} is not a verified fact")
    if c["staff_name"] not in body:
        problems.append("not signed by the portfolio owner")
    kids = {r["first_name"].lower() for r in db.rows("select first_name from children")}
    named = kids & set(re.findall(r"[a-z]+", body.lower()))
    if named:
        problems.append(f"names a child: {', '.join(sorted(named))}")
    if c["reason_code"] == "RECURRING_FAILED" and re.search(r"thank you for your (recent )?(gift|payment)", body, re.I):
        problems.append("thanks the donor for a payment that failed")
    return problems


def run_workflow(staff_id=None, limit=6, user="system") -> dict:
    run_id = uuid.uuid4().hex[:8]
    roles = {s["id"]: s["role"] for s in db.rows("select * from staff")}
    stats = {"queued": 0, "blocked": 0}
    for c in select_candidates(staff_id, limit):
        role = roles.get(c["staff_id"], "Staff")
        prompt = (f"Reason: {c['reason_code']}\nInstruction: {INSTRUCTION[c['reason_code']].format(**c['facts'])}\n"
                  f"Donor first name: {c['facts']['first_name']}\nSign as: {c['staff_name']}, {role}")
        letter = llm.structured("workflow_draft", SYSTEM, prompt, Letter, offline=lambda: offline_letter(c, role))
        problems = validate(c, letter)
        if problems:  # one retry, telling Claude what failed
            letter = llm.structured("workflow_draft", SYSTEM, prompt + f"\nFix these problems: {problems}", Letter,
                                    offline=lambda: offline_letter(c, role))
            problems = validate(c, letter)
        status = "blocked" if problems else "pending"
        stats["blocked" if problems else "queued"] += 1
        db.run("insert into drafts (run_id, donor_id, staff_id, reason_code, reason, facts, subject, body, problems, "
               "status) values (?,?,?,?,?,?,?,?,?,?)", (run_id, c["donor_id"], c["staff_id"], c["reason_code"],
                                                       c["reason"], c["facts"], letter.subject, letter.body,
                                                       problems, status))
    db.run("insert into app_events (user_name, event) values (?, 'generated_list')", (user,))
    return stats


def review(draft_id: int, action: str, reviewer: str, body=None, feedback=None, rating=None):
    d = db.one("select * from drafts where id=?", (draft_id,))
    if d["status"] != "pending":
        raise ValueError(f"already {d['status']}")
    status = {"approve": "approved", "edit": "edited", "reject": "rejected"}[action]
    body = body or d["body"]
    db.run("update drafts set status=?, body=?, reviewer=?, reviewed_at=datetime('now'), feedback=?, rating=? "
           "where id=?", (status, body, reviewer, feedback, rating, draft_id))
    if status != "rejected":
        db.run("insert into outbox (to_donor_id, subject, body, source) values (?,?,?,'followup')",
               (d["donor_id"], d["subject"], body))
        db.run("insert into contacts (id, donor_id, staff_id, contact_date, contact_type, notes) "
               "values (?,?,?,?, 'email', 'Follow-up letter')", (uuid.uuid4().hex, d["donor_id"], d["staff_id"],
                                                                 AS_OF))
        facts = json.loads(d["facts"])
        if d["reason_code"] == "THANK_YOU_MISSING":
            db.run("update gifts set thank_you_sent_on=? where id=?", (AS_OF, facts["gift_id"]))
    db.run("insert into app_events (user_name, event) values (?, ?)", (reviewer, f"draft_{status}"))
