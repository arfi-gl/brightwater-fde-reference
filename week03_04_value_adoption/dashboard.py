"""Week 4 adoption dashboard (Streamlit). Reads the app database directly (read-only).

Run:  streamlit run week03_04_value_adoption/dashboard.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # streamlit run puts only this folder on the path

import pandas as pd
import streamlit as st

from bw import db
from week03_04_value_adoption.adoption import adoption_summary

st.set_page_config(page_title="Brightwater adoption", layout="wide")
st.title("Follow-up assistant: adoption and value")

drafts = pd.DataFrame(db.query("""select dr.id, dr.status, dr.reviewer, dr.reason_code, dr.feedback_rating,
    dr.feedback, dr.created_at, dr.reviewed_at, s.name as owner from drafts dr left join staff s on s.id=dr.staff_id"""))
events = pd.DataFrame(db.query("select ts, user_name, event from app_events"))
cost = db.one("select coalesce(sum(cost_usd),0) usd, count(*) n, bool_or(mode='offline') off from llm_calls")

if drafts.empty:
    st.info("No usage yet. Run the workflow or the traffic simulator first.")
    st.stop()

reviewed = drafts[drafts.status.isin(["approved", "edited", "rejected"])]
summary = adoption_summary()
c = st.columns(6)
c[0].metric("Active users (7 days)", summary["active_users"])
c[1].metric("Drafts generated", summary["generated"])
c[2].metric("Sent", summary["sent"])
c[3].metric("Edited before sending", f"{summary['edited_share']:.0%}")
c[4].metric("Rejected", f"{summary['rejected_share']:.0%}")
c[5].metric("Avg usefulness (1-5)", f"{summary['avg_rating']:.1f}" if summary["avg_rating"] else "-")
if cost["off"]:
    st.caption("Some Claude calls ran in offline mode; cost figures exclude them.")
st.caption(f"Claude spend so far: ${float(cost['usd']):.2f} across {cost['n']} calls")

st.subheader("Funnel by portfolio owner")
st.dataframe(pd.DataFrame(summary["funnel"]), width="stretch")

st.subheader("Who is using it")
by_user = (events.groupby("user_name").agg(sessions=("event", "count"), last_seen=("ts", "max"))
           .join(reviewed.groupby("reviewer").agg(reviews=("id", "count"), avg_rating=("feedback_rating", "mean")),
                 how="left").fillna({"reviews": 0}))
st.dataframe(by_user, width="stretch")

st.subheader("Daily activity")
daily = events.assign(day=events.ts.dt.date).groupby(["day", "user_name"]).size().unstack(fill_value=0)
st.bar_chart(daily)

st.subheader("Outcome by reason")
st.dataframe(pd.crosstab(drafts.reason_code, drafts.status), width="stretch")

if len(reviewed):
    tt = (reviewed.reviewed_at - reviewed.created_at).dt.total_seconds() / 3600
    st.metric("Median hours from draft to decision", f"{tt.median():.1f}")

st.subheader("What staff said")
st.dataframe(reviewed[reviewed.feedback.notna() & (reviewed.feedback != "")][
    ["reviewer", "reason_code", "status", "feedback_rating", "feedback"]], width="stretch")
