"""Week 4 adoption dashboard (Streamlit). Reads the app database directly (read-only).

Run:  streamlit run week03_04_value_adoption/dashboard.py

GL gives you the page and the headline metrics. You add: the funnel by portfolio owner, who is using
it and when, outcomes by reason, and what staff said. Then deploy it to Streamlit Community Cloud.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # streamlit run puts only this folder on the path

import streamlit as st

from week03_04_value_adoption.adoption import adoption_summary

st.set_page_config(page_title="Brightwater adoption", layout="wide")
st.title("Follow-up assistant: adoption and value")

summary = adoption_summary()
c = st.columns(6)
c[0].metric("Active users (7 days)", summary["active_users"])
c[1].metric("Drafts generated", summary["generated"])
c[2].metric("Sent", summary["sent"])
c[3].metric("Edited before sending", f"{summary['edited_share']:.0%}")
c[4].metric("Rejected", f"{summary['rejected_share']:.0%}")
c[5].metric("Avg usefulness (1-5)", f"{summary['avg_rating']:.1f}" if summary["avg_rating"] else "-")

# TODO (Week 4): funnel by portfolio owner (summary["funnel"])
# TODO (Week 4): who is using it, and daily activity (app_events)
# TODO (Week 4): outcome by reason, and what staff said (drafts.feedback)
