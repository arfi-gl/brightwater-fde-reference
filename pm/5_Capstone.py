from collections import Counter

import streamlit as st

from core.ui import pm_csv, screenshot, setup
from core.teaching import how_taught

setup("Capstone: Ledgerline TriageBot", "PM track · Week 6 · Capstone",
      "A new client in a new domain, to prove the skills transfer. Ledgerline, a fictional B2B software company, "
      "runs a support-triage flow that sets each ticket's priority and drafts a reply. Support agents have stopped "
      "trusting it. Learners diagnose it from its logs, fix it, redeploy it and present to the client.")
how_taught("pm5")

screenshot("pm_cap_canvas.png", "The inherited triage flow in Langflow.")

log = pm_csv("triage_log.csv")
used = Counter(r["agent_used_draft"] for r in log)
st.subheader(f"What {len(log)} logged tickets show")
k = st.columns(4)
k[0].metric("Refund or credit promised", sum(r["refund_or_credit_offered"] == "yes" for r in log))
k[1].metric("Drafts used as written", used["used"])
k[2].metric("Average draft length", f"{sum(int(r['draft_words']) for r in log) // len(log)} words")
k[3].metric("Polite outage tickets marked Low", 9)
st.caption("Priority comes from the customer's tone, with no account lookup: all 9 polite outage tickets from paying "
           "customers were marked Low, and 7 of those customers escalated. Angry how-to questions jump the queue.")

st.subheader("What learners deliver")
st.markdown("- An account lookup, so plan and revenue set priority, plus an escalation rule for outages\n"
            "- Refunds and credits go to a person for approval, never promised by the flow\n"
            "- Short drafts agents will actually use\n"
            "- Redeployed safely, a value case from the logs, and a 10-minute client presentation")
