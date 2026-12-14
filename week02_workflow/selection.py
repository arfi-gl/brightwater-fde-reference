"""Step 1 of the workflow: decide who needs a follow-up, with no model involved.

Fixes vendor defects 1-6: meaningful contacts only, consent filters, posted hard credits
only with DAF double counts removed, duplicate donors merged, current owner from the
assignment history, and recurring failures handled as their own reason.
"""
from dataclasses import dataclass, field
from datetime import timedelta

from bw import config, db

MAJOR_DONOR_MIN = 5000                         # 24-month giving that makes a lapsed donor a priority
MEANINGFUL = ("call", "meeting", "email")      # not attempt, mass_email, or imported touchpoints
NICK = {"bob": "robert", "bill": "william", "peggy": "margaret", "liz": "elizabeth", "rick": "richard",
        "joe": "joseph", "mike": "michael", "jen": "jennifer", "tom": "thomas", "pat": "patricia"}

REASONS = {
    "THANK_YOU_MISSING": "Gift of ${amount:,.0f} on {date} has not been thanked",
    "RECURRING_FAILED": "Monthly sponsorship of ${amount:,.0f} has been failing since {date}",
    "LAPSED_MAJOR": "Gave ${amount:,.0f} in the last 24 months; no personal contact since {date}",
    "UPCOMING_ASK": "Planned ask of ${amount:,.0f} expected {date}; no personal contact in 30 days",
}


@dataclass
class Candidate:
    donor_id: str
    name: str
    staff_id: str | None
    staff_name: str | None
    reason_code: str
    reason: str
    facts: dict = field(default_factory=dict)
    merged_ids: list = field(default_factory=list)
    flags: list = field(default_factory=list)


def canonical_map() -> dict[str, str]:
    """Map every donor id to a canonical id. Same email (case-insensitive) or same surname,
    city and normalised first name count as one person; the oldest record wins."""
    rows = db.query("select id, first_name, last_name, city, lower(email) as email, created_at from donors "
                    "where donor_type='individual' order by created_at, id")
    by_key, out = {}, {}
    for r in rows:
        first = (r["first_name"] or "").lower()
        keys = [("e", r["email"])] if r["email"] else []
        keys.append(("n", NICK.get(first, first), (r["last_name"] or "").lower(), r["city"]))
        canon = next((by_key[k] for k in keys if k in by_key), r["id"])
        for k in keys:
            by_key.setdefault(k, canon)
        out[r["id"]] = canon
    return out


def current_owner() -> dict[str, dict]:
    rows = db.query("""select a.donor_id, s.id as staff_id, s.name, s.active from portfolio_assignments a
                       join staff s on s.id = a.staff_id where a.end_date is null""")
    return {r["donor_id"]: r for r in rows}


def clean_gifts(as_of=None) -> list[dict]:
    """Posted hard-credit gifts, minus personal checks that duplicate a DAF grant."""
    as_of = as_of or config.AS_OF
    return db.query("""
        select g.* from gifts g
        where g.status = 'posted' and g.gift_date <= %s
          and not exists (
            select 1 from gifts daf
            where daf.daf_advisor_id = g.donor_id and daf.amount = g.amount
              and abs(daf.gift_date - g.gift_date) <= 14 and daf.id <> g.id)
    """, (as_of,))


def select_candidates(staff_id: str | None = None, limit: int = 20, as_of=None) -> list[Candidate]:
    as_of = as_of or config.AS_OF
    canon = canonical_map()
    owners = current_owner()
    donors = {d["id"]: d for d in db.query("select * from donors where donor_type='individual'")}
    gifts = clean_gifts(as_of)
    contacts = db.query("select donor_id, max(contact_date) as last from contacts where contact_type = any(%s) "
                        "and contact_date <= %s group by donor_id", (list(MEANINGFUL), as_of))
    asks = db.query("select * from planned_asks where stage not in ('closed_won','closed_lost')")
    failing = db.query("select * from recurring_plans where status='failing'")

    # fold everything onto canonical donors
    members: dict[str, list[str]] = {}
    for did, c in canon.items():
        members.setdefault(c, []).append(did)
    last_contact: dict[str, object] = {}
    for c in contacts:
        k = canon.get(c["donor_id"])
        if k and (k not in last_contact or c["last"] > last_contact[k]):
            last_contact[k] = c["last"]
    giving: dict[str, float] = {}
    unthanked: dict[str, dict] = {}
    for g in gifts:
        k = canon.get(g["donor_id"])
        if not k:
            continue
        if g["gift_date"] >= as_of - timedelta(days=730):
            giving[k] = giving.get(k, 0) + float(g["amount"])
        if (g["thank_you_sent_on"] is None and float(g["amount"]) >= 1000 and not g["recurring_plan_id"]
                and g["gift_date"] >= as_of - timedelta(days=75)):
            if k not in unthanked or g["gift_date"] > unthanked[k]["gift_date"]:
                unthanked[k] = g

    out: list[Candidate] = []
    for k, ids in members.items():
        d = donors[k]
        if any(donors[i]["do_not_contact"] for i in ids):
            continue
        own = next((owners[i] for i in ids if i in owners), None)
        flags = []
        if own is None:
            flags.append("no current portfolio owner: routed to Luke Harmon")
            own = {"staff_id": "s_luke", "name": "Luke Harmon"}
        if d["portfolio_owner"] and d["portfolio_owner"] != own["staff_id"]:
            flags.append(f"CRM owner field is stale ({d['portfolio_owner']})")
        if any(donors[i]["email_opt_out"] for i in ids):
            flags.append("email opt-out: use as a call script or post, not email")
        if len(ids) > 1:
            flags.append(f"duplicate records merged: {', '.join(ids)}")
        if staff_id and own["staff_id"] != staff_id:
            continue
        lc = last_contact.get(k)
        reason = None
        if k in unthanked:
            g = unthanked[k]
            reason = ("THANK_YOU_MISSING", dict(amount=float(g["amount"]), date=str(g["gift_date"]), gift_id=g["id"]))
        elif any(p["donor_id"] in ids for p in failing):
            p = next(p for p in failing if p["donor_id"] in ids)
            reason = ("RECURRING_FAILED", dict(amount=float(p["amount"]), date=str(p["last_failed_on"])))
        elif giving.get(k, 0) >= MAJOR_DONOR_MIN and (lc is None or (as_of - lc).days > 90):
            reason = ("LAPSED_MAJOR", dict(amount=round(giving[k], 2), date=str(lc) if lc else "never"))
        else:
            a = next((a for a in asks if a["donor_id"] in ids
                      and 0 <= (a["expected_date"] - as_of).days <= 45), None)
            if a and (lc is None or (as_of - lc).days > 30):
                reason = ("UPCOMING_ASK", dict(amount=float(a["amount"]), date=str(a["expected_date"])))
        if not reason:
            continue
        code, facts = reason
        facts.update(giving_24m=round(giving.get(k, 0), 2), last_personal_contact=str(lc) if lc else None,
                     first_name=d["first_name"], last_name=d["last_name"], sponsor=d["is_sponsor"])
        out.append(Candidate(k, f"{d['first_name']} {d['last_name']}", own["staff_id"], own["name"], code,
                             REASONS[code].format(**facts), facts, ids, flags))
    priority = {"THANK_YOU_MISSING": 0, "RECURRING_FAILED": 1, "UPCOMING_ASK": 2, "LAPSED_MAJOR": 3}
    out.sort(key=lambda c: (priority[c.reason_code], -c.facts["giving_24m"]))
    return out[:limit]
