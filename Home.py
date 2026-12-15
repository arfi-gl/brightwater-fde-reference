"""Brightwater FDE running project demo.   Run:  streamlit run Home.py"""
import streamlit as st

st.set_page_config(page_title="Brightwater", layout="wide")

FS = [("fs/1_Vendor_app.py", "Wk 1 · Vendor app"), ("fs/2_Followups_review.py", "Wk 2-3 · Follow-ups review"),
      ("fs/3_Value_and_adoption.py", "Wk 3-4 · Value and adoption"), ("fs/4_Board_view.py", "Wk 6 · Board view"),
      ("fs/5_Next_best_action.py", "Wk 8 · Next best action"), ("fs/6_Child_updates.py", "Wk 9 · Child updates")]
PM = [("pm/1_Vendor_flow.py", "Wk 1 · Test the vendor flow"), ("pm/2_Fixed_steps.py", "Wk 2-4 · Fixed steps and value"),
      ("pm/3_Agent.py", "Wk 5A · Agent with limits"), ("pm/4_Readiness_review.py", "Wk 5B · Readiness review"),
      ("pm/5_Capstone.py", "Wk 6 · Capstone")]

st.navigation({
    "Overview": [st.Page("views/home.py", title="Home", default=True)],
    "Full Stack track (code)": [st.Page(p, title=t) for p, t in FS],
    "PM track (Langflow, no code)": [st.Page(p, title=t) for p, t in PM],
}).run()
