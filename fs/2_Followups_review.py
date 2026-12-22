import json

import streamlit as st

from core import db, followup
from core.ui import setup, table
from core.teaching import how_taught

setup("Donor follow-ups", "Weeks 2-3 · rebuild as a workflow",
      "Rules pick who needs a follow-up and why. Claude drafts the letter from verified facts only. "
      "Code checks the draft. A staff member approves, edits or rejects. Only then does anything reach the outbox.")
how_taught("fs2")

staff = {"All": None, "Carla Mendes": "s_carla", "Ben Adeyemi": "s_ben", "Grace Liu": "s_grace", "Luke Harmon": "s_luke"}
c1, c2, c3 = st.columns([2, 1, 1])
who = c1.selectbox("Reviewing as", list(staff)[1:])
n = c2.number_input("Letters to draft", 1, 20, 5)
if c3.button("Draft letters", type="primary"):
    with st.spinner("Selecting and drafting..."):
        st.toast(f"Drafted: {followup.run_workflow(staff[who], int(n), who)}")

with st.expander("Who the rules would pick right now"):
    table([{"Donor": c["name"], "Reason": c["reason"], "Owner": c["staff_name"], "Flags": "; ".join(c["facts"]["flags"])}
           for c in followup.select_candidates(limit=50)])

pending = db.rows("select d.*, n.first_name || ' ' || n.last_name donor from drafts d join donors n on n.id=d.donor_id "
                  "where status in ('pending','blocked') order by d.id")
st.subheader(f"Review queue ({len(pending)})")
for d in pending:
    with st.expander(f"{d['donor']} · {d['reason']}" + (" · BLOCKED" if d["status"] == "blocked" else ""),
                     expanded=d is pending[0]):
        problems = json.loads(d["problems"])
        if problems:
            st.error("Blocked by checks: " + "; ".join(problems))
        st.caption(f"Subject: {d['subject']}")
        body = st.text_area("Letter", d["body"], height=260, key=f"b{d['id']}")
        flags = json.loads(d["facts"]).get("flags")
        if flags:
            st.caption("Flags: " + "; ".join(flags))
        if d["status"] == "pending":
            a, b, c = st.columns(3)
            if a.button("Approve", key=f"a{d['id']}"):
                followup.review(d["id"], "edit" if body != d["body"] else "approve", who, body=body)
                st.rerun()
            if c.button("Reject", key=f"r{d['id']}"):
                followup.review(d["id"], "reject", who, feedback="rejected in review")
                st.rerun()

st.subheader("Outbox (what would be sent)")
table(db.rows("select ts, to_donor_id, subject from outbox where source='followup' order by id desc"))
