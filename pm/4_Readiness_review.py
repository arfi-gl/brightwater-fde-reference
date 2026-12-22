import re
from collections import Counter

import streamlit as st

from core.ui import pm_csv, setup, table
from core.teaching import how_taught

setup("Readiness review of a live pipeline", "PM track · Week 5, part B · Production literacy",
      "The vendor also runs a pipeline that drafts monthly updates about each child for their sponsor. Learners "
      "don't get the code. They get a month of its run logs and the open incidents, and write a production-readiness "
      "review: how much autonomy, where a person must approve, and what engineering must prove first.")
how_taught("pm4")

runs, incidents = pm_csv("child_update_runs.csv"), pm_csv("incidents.csv")
sensitive = re.compile(r"hospital|ARV|court|counsel|biological mother", re.I)
dupes = sum(n - 1 for n in Counter((r["child_id"], r["draft"]) for r in runs).values() if n > 1)

st.subheader("What the logs show (computed live from the files)")
k = st.columns(5)
k[0].metric("Updates sent", len(runs))
k[1].metric("Sent with no human review", sum(r["review_status"] == "auto_sent_after_24h" for r in runs))
k[2].metric("Health, legal or family details", sum(bool(sensitive.search(r["draft"])) for r in runs))
k[3].metric("Photos without consent", sum(r["photo_attached"] == "yes" and r["photo_consent_on_file"] == "no" for r in runs))
k[4].metric("Sent twice", dupes)

st.subheader("Open incidents")
table([{"Reported": i["reported_at"][:10], "By": i["reported_by"], "What happened": i["summary"],
        "Owner": i["owner"] or "nobody", "Status": i["status"]} for i in incidents])

st.subheader("A few of the updates")
flagged = [r for r in runs if sensitive.search(r["draft"])][:4]
table([{"Run": r["run_id"], "Review": r["review_status"], "Photo consent": r["photo_consent_on_file"],
        "Draft": r["draft"]} for r in flagged])

st.subheader("What a good review asks engineering to prove")
st.markdown("- A consent check before anything is drafted, and no photo without photo consent\n"
            "- Surnames and health, legal and family details removed before and after Claude\n"
            "- A named staff reviewer for every update, and no auto-send on a timer\n"
            "- No duplicate sends, an audit log, and a named owner for every incident")
st.caption("The Full Stack track fixes a similar pipeline in code in Week 9.")
