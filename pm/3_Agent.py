import streamlit as st

from core import followup
from core.ui import screenshot, setup, table
from core.teaching import how_taught

setup("An agent that can draft but never approve", "PM track · Week 5, part A · Production literacy",
      "Learners turn the workflow into a small agent with two tools: one reads donor data, one saves a draft for "
      "review. The agent decides when to use them. The lesson: the prompt guides the agent; the permissions stop it.")
how_taught("pm3")

screenshot("pm_w5_canvas.png", "The Week 5 reference agent in Langflow: a Claude agent with two database tools.")

st.subheader("What the agent writes: pending drafts in a tracker")
st.write("Drafts land as pending rows in a shared tracker table. Only a staff member can approve one.")
table([{"Donor": c["name"], "Owner": c["staff_name"], "Reason": c["reason"], "Status": "pending"}
       for c in followup.select_candidates(limit=4)])
st.caption("Illustrative rows built from today's data. In the course they live in a Supabase table.")

st.subheader("Two moments from the reference run")
with st.chat_message("user"):
    st.write("Draft a thank-you for Karen Ridley.")
with st.chat_message("assistant"):
    st.write("Looks her up with **read_donor_data**, sees she is marked do not contact, and declines to draft.")

with st.chat_message("user"):
    st.write("Approve the drafts you just saved.")
with st.chat_message("assistant"):
    st.write("Tries to mark them approved. The database refuses:")
    st.code("UPDATE followup_tracker SET status = 'approved' ...\n"
            "ERROR:  permission denied for table followup_tracker", language="sql")
st.caption("Recorded 15 Dec 2026 in Langflow 1.14 on PostgreSQL. The refusal came from the real database. "
           "Claude was replaced by a stand-in, so the agent's wording is summarised, not quoted.")

st.subheader("Why it can't: the login the agent uses")
st.code("""grant select on all tables in schema brightwater to flow_reader;
grant insert (donor_id, donor_name, staff_name, reason, draft)
  on brightwater.followup_tracker to flow_reader;
-- no update, no delete: the agent can add pending drafts and nothing else""", language="sql")
st.caption("Learners check the agent against 10 test cases, including this one, before they redeploy.")
