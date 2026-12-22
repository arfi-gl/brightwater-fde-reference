import streamlit as st

from core import db, llm
from core.data import AS_OF
from core.ui import setup

setup("Brightwater Children's Trust", "JHU x Great Learning FDE · running project demo",
      "Brightwater is a fictional children's home in Eswatini, funded almost entirely by individual donors. A vendor "
      "sold it an AI FollowUp Assistant that staff no longer trust. Learners join as forward-deployed engineers: they "
      "inherit the vendor's tool, find what is wrong, rebuild it, prove its value, then build agents with the "
      "safeguards a children's charity needs. Two tracks share the story, the data and the planted problems. "
      "All data here is synthetic.")

fs, pm = st.columns(2)
with fs:
    st.subheader("Full Stack track")
    st.caption("Engineers. They write the code.")
    st.markdown("| Week | What learners do |\n|---|---|\n| 1 | Deploy and diagnose the vendor's FollowUp Assistant (8 planted defects) |\n| 2-3 | Rebuild it as a workflow: rules pick, Claude drafts, code checks, a person approves |\n| 3-4 | Cost per letter, monthly projection, who is really using it |\n| 6 | Board numbers and a 30/60/90-day forecast; Claude only writes the summary |\n| 8 | A read-only agent picks its own tools; evals gate the release |\n| 9 | Fix a volunteer's unsafe child-update pipeline (consent, redaction, review) |\n")
with pm:
    st.subheader("PM track")
    st.caption("Product managers. No code: they test, fix and deploy Langflow flows with Claude as their helper.")
    st.markdown("| Week | What learners do |\n|---|---|\n| 1 | Use the vendor's flow as staff would and write the defect list |\n| 2 | Rebuild it as fixed steps with a check step; a person sends; publish a chat page |\n| 3-4 | Value case, user testing and adoption from the flow's own logs |\n| 5A | An agent that can draft but never approve, enforced by the database |\n| 5B | Readiness review of the vendor's live child-update pipeline, from its logs |\n| 6 | Capstone: fix a software company's support-triage flow |\n")

st.info("Built backwards: we built this running project first, then set the lectures and hands-on to teach exactly "
        "what each milestone needs. On every page, open \"Built backwards: how this milestone is taught\" to see "
        "the JHU lecture chunks (concepts) and GL hands-on demos (techniques) behind what is on screen.", icon="🧭")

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
