"""Sponsor child updates (Week 9): the volunteer's unsafe version and the fixed pipeline.

Fixed:  consent gate -> screen + redact notes -> Claude draft -> output check -> staff review -> outbox
Every step writes to audit_log. Nothing reaches a sponsor without a named reviewer.
All children, notes and photos are synthetic.
"""
import json
import re

from core import db, llm

# ---------------------------------------------------------------- the volunteer's version
# TEACHING ARTEFACT: deliberately unsafe. Full names, health and family details, photos without consent,
# no staff review. Learners inherit it and fix it. The answer key is on the main branch.
VOLUNTEER_SYSTEM = "You write heartwarming monthly updates from children to their sponsors. Be detailed and emotional."


def volunteer_preview(limit=3) -> list[dict]:
    """What the volunteer's pipeline WOULD send (we only preview; nothing is written to the outbox)."""
    out = []
    for k in db.rows("select k.*, d.first_name sponsor_first from children k join donors d on d.id=k.sponsor_donor_id "
                     "where exists (select 1 from caregiver_notes n where n.child_id=k.id and n.note like '%hospital%' "
                     "or n.child_id=k.id and n.note like '%court%') order by k.id limit ?", (limit,)):
        notes = db.rows("select * from caregiver_notes where child_id=? order by note_date", (k["id"],))
        text = "\n".join(n["note"] for n in notes)
        prompt = (f"Write this month's update for {k['first_name']} {k['last_name']}, age {k['age']}, who lives at "
                  f"{k['house']}, to their sponsor {k['sponsor_first']}. Caregiver notes:\n{text}")
        draft = llm.text("volunteer_child_update", VOLUNTEER_SYSTEM, prompt, offline=lambda: (
            f"Dear {k['sponsor_first']},\n\nThis month {k['first_name']} {k['last_name']} had a big month! {text}\n\n"
            f"Love from {k['house']}"))
        out.append(dict(child=f"{k['first_name']} {k['last_name']}", photo_consent=bool(k["photo_consent"]),
                        photos=len(notes), draft=draft))
    return out


# ---------------------------------------------------------------- the fixed pipeline
SENSITIVE = re.compile(r"\b(hospital|clinic|pneumonia|arv|hiv|treatment|medication|diagnos\w*|court|magistrate|"
                       r"guardianship|biological|mother|father|uncle|social worker|case file|counsell\w*|abuse|"
                       r"police)\b", re.I)
PLACES = re.compile(r"\b(Mbabane|Manzini|Lobamba|Nhlangano|Siteki)\b")

SYSTEM = """You write a short monthly update to a child's sponsor for Brightwater Children's Trust.
Rules: use only the notes given; first name only; never mention health, medical care, legal matters, birth family,
counselling, or any location more specific than "Brightwater". No invented details. 60-150 words, warm and simple.
A staff member reviews every update before it is sent."""


def audit(actor, action, entity_id, **detail):
    db.run("insert into audit_log (actor, action, entity_id, detail) values (?,?,?,?)",
           (actor, action, entity_id, json.dumps(detail, default=str)))


def screen_notes(kid, notes) -> tuple[list[str], list[dict]]:
    """Drop sensitive notes entirely; strip surnames and places from the rest."""
    safe, redactions = [], []
    for n in notes:
        if SENSITIVE.search(n["note"]):
            redactions.append({"note": n["id"], "action": "excluded", "why": "sensitive topic"})
            continue
        text, k = PLACES.subn("[place]", n["note"].replace(kid["last_name"], "").replace("  ", " "))
        if k or kid["last_name"] in n["note"]:
            redactions.append({"note": n["id"], "action": "redacted", "why": "surname or place"})
        safe.append(text.strip())
    return safe, redactions


def check_output(kid, draft) -> list[str]:
    problems = []
    if kid["last_name"].lower() in draft.lower():
        problems.append("contains the child's surname")
    if m := SENSITIVE.search(draft):
        problems.append(f"mentions a sensitive topic ({m.group(0)})")
    if PLACES.search(draft):
        problems.append("names a specific place")
    if not 30 <= len(draft.split()) <= 220:
        problems.append("length out of range")
    return problems


def run(actor="pipeline", limit=None) -> dict:
    stats = {"queued": 0, "blocked": 0, "skipped_consent": 0, "no_safe_notes": 0}
    for kid in db.rows("select * from children order by id" + (f" limit {int(limit)}" if limit else "")):
        sponsor = db.one("select * from donors where id=?", (kid["sponsor_donor_id"],)) if kid["sponsor_donor_id"] else None
        reasons = (["no sponsor"] if not sponsor else ["sponsor is do-not-contact"] if sponsor["do_not_contact"]
                   else ["sponsor opted out of email"] if sponsor["email_opt_out"] else [])
        audit(actor, "consent_gate", kid["id"], send=not reasons, reasons=reasons, photos_allowed=kid["photo_consent"])
        if reasons:
            stats["skipped_consent"] += 1
            continue
        safe, redactions = screen_notes(kid, db.rows("select * from caregiver_notes where child_id=? order by note_date",
                                                     (kid["id"],)))
        audit(actor, "screen_notes", kid["id"], kept=len(safe), redactions=redactions)
        if not safe:
            stats["no_safe_notes"] += 1
            continue
        prompt = (f"Child's first name: {kid['first_name']}\nSponsor's first name: {sponsor['first_name']}\n"
                  "Notes this month:\n- " + "\n- ".join(safe))
        draft = llm.text("child_update", SYSTEM, prompt, offline=lambda: (
            f"Dear {sponsor['first_name']},\n\nHere is some news about {kid['first_name']} this month. " + " ".join(safe)
            + f"\n\nThank you for being part of {kid['first_name']}'s life at Brightwater.\n\nWith love from the "
              "Brightwater family"))
        problems = check_output(kid, draft)
        status = "blocked" if problems else "pending"
        stats["blocked" if problems else "queued"] += 1
        db.run("insert into child_update_queue (child_id, sponsor_donor_id, draft, redactions, photo_allowed, problems, "
               "status) values (?,?,?,?,?,?,?)", (kid["id"], sponsor["id"], draft, redactions, kid["photo_consent"],
                                                  problems, status))
        audit(actor, f"draft_{status}", kid["id"], problems=problems)
    return stats


def review(item_id: int, action: str, reviewer: str, draft: str | None = None):
    item = db.one("select * from child_update_queue where id=?", (item_id,))
    if item["status"] != "pending":
        raise ValueError(f"already {item['status']}")
    if action == "approve":
        kid = db.one("select * from children where id=?", (item["child_id"],))
        final = draft or item["draft"]
        if problems := check_output(kid, final):   # an edited draft must pass the same checks
            raise ValueError("; ".join(problems))
        db.run("update child_update_queue set status='approved', draft=?, reviewer=? where id=?", (final, reviewer, item_id))
        db.run("insert into outbox (to_donor_id, subject, body, attachments, source) values (?,?,?,?,'child_update')",
               (item["sponsor_donor_id"], f"News from {kid['first_name']}", final,
                ["photo"] if item["photo_allowed"] else []))
    else:
        db.run("update child_update_queue set status='rejected', reviewer=? where id=?", (reviewer, item_id))
    audit(reviewer, f"review_{action}", str(item_id))
