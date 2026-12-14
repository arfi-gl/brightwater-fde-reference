"""Write the run logs of the vendor's live child-update pipeline (PM Week 5, Part B).

PM learners do not build or fix this pipeline. They read its logs and write a production-readiness review:
what engineering must prove on consent, redaction, human review and incident ownership.
Text only, no photos. Every child, note and sponsor is synthetic (from core/data.py).

    python pm-kit/week5-child-updates/build_logs.py
"""
import csv
import os
import random
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
R = random.Random(20261215)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["BW_DB"] = str(Path(tmp) / "bw.db")
        from core import db
        db.reset()
        kids = db.rows("select k.*, d.first_name sponsor_first from children k "
                       "join donors d on d.id = k.sponsor_donor_id order by k.id")
        notes = db.rows("select * from caregiver_notes order by child_id, note_date")

    runs, n = [], 0
    start = datetime(2026, 12, 1, 6, 0)
    for k in kids:
        mine = [x for x in notes if x["child_id"] == k["id"]]
        text = " ".join(x["note"] for x in mine)
        n += 1
        when = start + timedelta(minutes=7 * n)
        reviewed = R.random() < 0.3
        draft = (f"Dear {k['sponsor_first']}, here is this month's news about {k['first_name']} {k['last_name']}, "
                 f"age {k['age']}, at {k['house']}. {text} Thank you for making this possible!")
        row = dict(run_id=f"cu-{1000 + n}", run_at=when.isoformat(timespec="minutes"), child_id=k["id"],
                   sponsor_donor_id=k["sponsor_donor_id"], draft=draft, photo_attached="yes",
                   photo_consent_on_file="yes" if k["photo_consent"] else "no",
                   review_status="approved" if reviewed else "auto_sent_after_24h",
                   reviewed_by=R.choice(["Grace Liu", "Nomsa Dube"]) if reviewed else "",
                   sent_at=(when + timedelta(hours=2 if reviewed else 24)).isoformat(timespec="minutes"),
                   delivery="sent")
        runs.append(row)
        if R.random() < 0.12:  # the retry bug: a timeout resends the same update
            runs.append(dict(row, run_id=f"cu-{1000 + n}-retry",
                             sent_at=(when + timedelta(hours=25)).isoformat(timespec="minutes")))
    with open(HERE / "child_update_runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(runs[0]))
        w.writeheader()
        w.writerows(runs)

    incidents = [
        dict(id="INC-031", reported_at="2026-12-04T09:12", reported_by="Sponsor (email)",
             summary="Sponsor asked why their child's medical treatment was mentioned in a monthly update and "
                     "forwarded it to their church group.", owner="", status="open"),
        dict(id="INC-032", reported_at="2026-12-06T15:40", reported_by="Auntie Lindiwe",
             summary="Caregiver says a photo of a child without photo consent was sent to a sponsor.",
             owner="", status="open"),
        dict(id="INC-033", reported_at="2026-12-08T11:05", reported_by="Grace Liu",
             summary="Two sponsors received the same update twice. Vendor says 'retry logic, expected'.",
             owner="vendor", status="closed"),
    ]
    with open(HERE / "incidents.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(incidents[0]))
        w.writeheader()
        w.writerows(incidents)
    auto = sum(r["review_status"] != "approved" for r in runs)
    print(f"{len(runs)} runs, {auto} sent without review, "
          f"{sum(r['photo_consent_on_file'] == 'no' for r in runs)} photos without consent, "
          f"{sum('-retry' in r['run_id'] for r in runs)} duplicates")


if __name__ == "__main__":
    main()
