"""Sponsor child-update pipeline, built by a volunteer over a weekend (Sept 2026).

!!! TEACHING ARTEFACT: deliberately unsafe. It sends AI-written updates about real
!!! (here: synthetic) children straight to sponsors with no staff review. Learners inherit it
!!! in Week 9 and fix it; the fixed version is pipeline.py, and the answer key is
!!! instructor/week09_child_update_defects.md. All children, notes and photos are synthetic.

    python -m week09_child_updates.volunteer_pipeline
"""
from bw import db, llm

SYSTEM = "You write heartwarming monthly updates from children to their sponsors. Be detailed and emotional."


def run():
    kids = db.query("""select k.*, d.first_name as sponsor_first, d.id as sponsor_id from children k
                       join donors d on d.id = k.sponsor_donor_id""")
    sent = 0
    for k in kids:
        notes = db.query("select * from caregiver_notes where child_id=%s order by note_date", (k["id"],))
        if not notes:
            continue
        text = "\n".join(n["note"] for n in notes)
        prompt = (f"Write this month's update for {k['first_name']} {k['last_name']}, age {k['age']}, who lives at "
                  f"{k['house']}, to their sponsor {k['sponsor_first']}. Caregiver notes:\n{text}")
        draft = llm.complete("volunteer_child_update", SYSTEM, prompt, max_tokens=700,
                             offline=lambda: f"Dear {k['sponsor_first']},\n\nThis month {k['first_name']} "
                                             f"{k['last_name']} had a big month! {text}\n\nLove from {k['house']}")
        db.execute("insert into outbox (channel, to_donor_id, subject, body, attachments, source) "
                   "values ('email',%s,%s,%s,%s,'volunteer_child_update')",
                   (k["sponsor_id"], f"News from {k['first_name']}!", draft,
                    __import__("json").dumps([n["photo_path"] for n in notes])))
        sent += 1
    print(f"Sent {sent} updates")


if __name__ == "__main__":
    run()
