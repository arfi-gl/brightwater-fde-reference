"""Brightwater FDE running project: home page.   Run:  streamlit run Home.py"""
import streamlit as st

from core import db, llm
from core.data import AS_OF
from core.ui import setup, table

setup("Brightwater Children's Trust", "FDE Full Stack · running project prototype (v0)",
      "Brightwater is a fictional children's home in Eswatini, funded almost entirely by individual donors. "
      "Learners join as forward-deployed engineers: they inherit a vendor's broken tool, fix it, prove its value, "
      "then build agents on top. All data here is synthetic.")

st.subheader("The weeks, in order")
table([
    {"Page": "1 · Vendor app", "What happens": "Deploy and diagnose the vendor's FollowUp Assistant (8 planted defects)"},
    {"Page": "2 · Follow-ups review", "What happens": "Weeks 2-3: rebuild it as a workflow (rules pick, Claude drafts, code checks, a person approves)"},
    {"Page": "3 · Value and adoption", "What happens": "Weeks 3-4: cost per letter, monthly projection, who is really using it"},
    {"Page": "4 · Board view", "What happens": "Week 6: board numbers and a 30/60/90-day forecast; Claude only writes the summary"},
    {"Page": "5 · Next best action", "What happens": "Week 8: a read-only agent picks its own tools; evals gate the release"},
    {"Page": "6 · Child updates", "What happens": "Week 9: fix a volunteer's unsafe pipeline (consent, redaction, staff review)"},
])

st.subheader("The data")
c = st.columns(4)
c[0].metric("Donors", db.one("select count(*) n from donors")["n"])
c[1].metric("Gifts", db.one("select count(*) n from gifts")["n"])
c[2].metric("Children", db.one("select count(*) n from children")["n"])
c[3].metric("Data as of", str(AS_OF))

spent = db.one("select coalesce(sum(cost_usd),0) s, count(*) n from llm_calls")
st.caption(f"Claude: {'live, model ' + llm.MODEL if llm.live() else 'offline'} · {spent['n']} calls logged · "
           f"${spent['s']:.4f} spent (cap ${llm.SPEND_CAP_USD:.0f})")

if st.button("Reset all data to the starting point"):
    db.reset()
    st.success("Data rebuilt from the seed. Every page is back to its starting state.")
