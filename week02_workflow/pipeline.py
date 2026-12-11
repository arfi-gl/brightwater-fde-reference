"""The deterministic follow-up workflow: select -> draft -> validate -> review queue.

Nothing is sent from here. Approved drafts go to the outbox only after a person approves
them in the review screen (see api.py).
"""
import json
import uuid

from bw import db
from week02_workflow import drafting
from week02_workflow.selection import select_candidates


def log_event(user: str, event: str, **detail):
    db.execute("insert into app_events (user_name, event, detail) values (%s,%s,%s)",
               (user, event, json.dumps(detail, default=str)))


def run(staff_id: str | None = None, limit: int = 10, requested_by: str = "system") -> dict:
    run_id = f"run_{uuid.uuid4().hex[:8]}"
    roles = {r["id"]: r["role"] for r in db.query("select id, role from staff")}
    # skip donors already in the queue or followed up in the last 30 days
    pending = {r["donor_id"] for r in db.query(
        "select donor_id from drafts where status in ('pending','blocked') "
        "or (status in ('approved','edited') and reviewed_at > now() - interval '30 days')")}
    cands = [c for c in select_candidates(staff_id, limit * 2) if c.donor_id not in pending][:limit]
    summary = {"selected": len(cands), "queued": 0, "blocked": 0, "retried": 0}
    for c in cands:
        role = roles.get(c.staff_id, "Staff")
        letter = drafting.draft(c, role, run_id)
        problems = drafting.validate(c, letter)
        if problems:
            summary["retried"] += 1
            letter = drafting.draft(c, role, run_id, feedback="; ".join(problems))
            problems = drafting.validate(c, letter)
        status = "blocked" if problems else "pending"
        summary["blocked" if problems else "queued"] += 1
        db.execute("""insert into drafts (run_id, donor_id, staff_id, reason_code, reason, facts, subject, body,
                        validation, status) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                   (run_id, c.donor_id, c.staff_id, c.reason_code, c.reason,
                    json.dumps({**c.facts, "flags": c.flags, "merged_ids": c.merged_ids}),
                    letter.subject, letter.body, json.dumps({"problems": problems}), status))
    db.execute("insert into runs (id, kind, requested_by, params, summary) values (%s,'followup',%s,%s,%s)",
               (run_id, requested_by, json.dumps({"staff_id": staff_id, "limit": limit}), json.dumps(summary)))
    log_event(requested_by, "run_created", run_id=run_id, **summary)
    return {"run_id": run_id, **summary}


def review(draft_id: str, action: str, reviewer: str, subject: str | None = None, body: str | None = None,
           feedback: str | None = None, rating: int | None = None) -> dict:
    d = db.one("select * from drafts where id=%s", (draft_id,))
    if not d:
        raise KeyError(draft_id)
    if d["status"] not in ("pending", "blocked"):
        raise ValueError(f"draft already {d['status']}")
    if action not in ("approve", "edit", "reject"):
        raise ValueError("action must be approve, edit or reject")
    status = {"approve": "approved", "edit": "edited", "reject": "rejected"}[action]
    subject, body = subject or d["subject"], body or d["body"]
    db.execute("""update drafts set status=%s, subject=%s, body=%s, reviewer=%s, reviewed_at=now(), feedback=%s,
                  feedback_rating=%s where id=%s""", (status, subject, body, reviewer, feedback, rating, draft_id))
    if status in ("approved", "edited"):
        db.execute("insert into outbox (channel, to_donor_id, subject, body, source) values ('email',%s,%s,%s,%s)",
                   (d["donor_id"], subject, body, "followup_workflow"))
        db.execute("insert into contacts (id, donor_id, staff_id, contact_date, contact_type, notes) "
                   "values (%s,%s,%s,current_date,'email',%s)",
                   (f"c_{uuid.uuid4().hex[:10]}", d["donor_id"], d["staff_id"], f"Follow-up: {subject}"))
        if d["reason_code"] == "THANK_YOU_MISSING" and d["facts"].get("gift_id"):
            db.execute("update gifts set thank_you_sent_on=current_date where id=%s", (d["facts"]["gift_id"],))
    log_event(reviewer, f"draft_{status}", draft_id=draft_id, reason_code=d["reason_code"], rating=rating,
              seconds_in_queue=None)
    return {"id": draft_id, "status": status}
