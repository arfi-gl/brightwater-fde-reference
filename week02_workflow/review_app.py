"""Staff review screen (Streamlit). Deploy to Streamlit Community Cloud with secrets
API_URL and APP_TOKEN pointing at the Render API.

Learner scaffold: GL ships this screen pre-built in the Week 2 starter, so the week goes on
the workflow behind it (selection, drafting with a schema, validation, the review API).
It only talks to the API (GET /staff, POST /runs, GET /queue, POST /drafts/{id}/review), so it
works unchanged once learners' endpoints return the same shapes. Weeks 3-4 extend it with ratings and feedback.

Run:  streamlit run week02_workflow/review_app.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # streamlit run puts only this folder on the path

import os

import httpx
import streamlit as st

def setting(key: str, default: str) -> str:
    if os.getenv(key):
        return os.environ[key]
    try:
        return st.secrets[key]
    except Exception:
        return default


API_URL = setting("API_URL", "http://localhost:8000")
TOKEN = setting("APP_TOKEN", "dev-token")


def api(method, path, **kw):
    r = httpx.request(method, API_URL + path, headers={"x-token": TOKEN}, timeout=120, **kw)
    r.raise_for_status()
    return r.json()


st.set_page_config(page_title="Brightwater follow-ups", layout="wide")
health = api("GET", "/health")
st.title("Donor follow-ups for review")
if health["llm_mode"] != "live":
    st.warning("Offline mode: drafts are template stand-ins, not Claude output. Set ANTHROPIC_API_KEY on the API.")

staff = api("GET", "/staff")
names = {s["name"]: s for s in staff}
me = st.sidebar.selectbox("You are", list(names))
user = names[me]
if st.session_state.get("viewed") != me:
    api("POST", "/events", json={"user": me, "event": "queue_viewed", "detail": {}})
    st.session_state["viewed"] = me
only_mine = st.sidebar.checkbox("Only my donors", value=user["id"] != "s_luke")
if st.sidebar.button("Generate this week's list"):
    with st.spinner("Selecting donors and drafting..."):
        res = api("POST", "/runs", json={"staff_id": user["id"] if only_mine else None, "limit": 8,
                                         "requested_by": me})
    st.sidebar.success(f"{res['queued']} drafts queued, {res['blocked']} blocked by checks")

tab_pending, tab_blocked, tab_done = st.tabs(["To review", "Blocked by checks", "Reviewed"])
params = {"staff_id": user["id"]} if only_mine else {}

with tab_pending:
    items = api("GET", "/queue", params={**params, "status": "pending"})
    if not items:
        st.info("Nothing waiting. Generate this week's list from the sidebar.")
    for i, d in enumerate(items):
        with st.expander(f"{d['donor_name']}: {d['reason']}", expanded=i == 0):
            for flag in d["facts"].get("flags", []):
                st.caption(f"⚠ {flag}")
            subject = st.text_input("Subject", d["subject"], key=f"s{d['id']}")
            body = st.text_area("Letter", d["body"], height=300, key=f"b{d['id']}")
            rating = st.slider("How useful was this draft?", 1, 5, 4, key=f"r{d['id']}")
            feedback = st.text_input("Feedback (optional)", key=f"f{d['id']}")
            c1, c2 = st.columns(2)
            edited = subject != d["subject"] or body != d["body"]
            if c1.button("Approve and send" + (" (edited)" if edited else ""), key=f"a{d['id']}"):
                api("POST", f"/drafts/{d['id']}/review",
                    json={"action": "edit" if edited else "approve", "reviewer": me, "subject": subject,
                          "body": body, "feedback": feedback, "rating": rating})
                st.rerun()
            if c2.button("Reject", key=f"x{d['id']}"):
                api("POST", f"/drafts/{d['id']}/review",
                    json={"action": "reject", "reviewer": me, "feedback": feedback, "rating": rating})
                st.rerun()

with tab_blocked:
    for d in api("GET", "/queue", params={**params, "status": "blocked"}):
        with st.expander(f"{d['donor_name']}: {d['reason']}"):
            st.error("; ".join(d["validation"]["problems"]))
            st.text(d["body"])

with tab_done:
    rows = []
    for s in ("approved", "edited", "rejected"):
        rows += api("GET", "/queue", params={**params, "status": s})
    st.dataframe([{k: r[k] for k in ("donor_name", "reason_code", "status", "reviewer", "feedback_rating",
                                     "feedback")} for r in rows], width='stretch')
