import streamlit as st

from core import followup
from core.ui import persona_interview, setup, table
from core.teaching import how_taught

setup("FollowUp Assistant (vendor version)", "Week 1 · inherit and diagnose",
      "This is the tool a vendor sold Brightwater. Staff say it 'suggests the wrong people'. Learners deploy it as-is, "
      "then find what is wrong. Nothing here is sent anywhere.")
how_taught("fs1")
persona_interview()

st.subheader("Then use the vendor's tool")
st.warning("Deliberately buggy teaching artefact. In the course, learners find and fix these defects.", icon="⚠️")

rows = followup.vendor_suggestions()
table([{"Donor": f"{d['first_name']} {d['last_name']}", "Lifetime giving": f"${d['lifetime']:,.0f}",
        "Last gift": f"${d['last_gift']['amount']:,.0f} ({d['last_gift']['status']})", "Owner": d["owner_name"],
        "Last contact": d["last_contact"]} for d in rows])

pick = st.selectbox("Write a letter for", rows, format_func=lambda d: f"{d['first_name']} {d['last_name']}")
if st.button("Generate letter"):
    st.text_area("Letter", followup.vendor_letter(pick), height=220)

with st.expander("Hints for learners"):
    st.markdown("- Compare the list with the do-not-contact flags in the CRM.\n"
                "- Look at the status of the 'last gift'.\n- Who owns these donors today?\n"
                "- Does the letter contain anything you can't verify?")
