import streamlit as st

from core import db, followup, value
from core.ui import screenshot, setup, table
from core.teaching import how_taught

setup("Rebuild it as fixed steps", "PM track · Weeks 2-4 · From problem to prototype, then prove it",
      "Learners rebuild the flow, with Claude's help, as fixed steps: rules choose the donors, Claude drafts from "
      "verified facts, a second step checks every draft, and a person still sends. They deploy it on their own "
      "Langflow and publish it as a staff chat page.")
how_taught("pm2")

screenshot("pm_w2_canvas.png", "The Week 2 reference flow in Langflow.")

st.subheader("1 · Rules choose who and why")
st.write("Who gets a letter is a business rule, so it is a fixed database step, not a prompt instruction. "
         "Do-not-contact donors, duplicates and stale owners are handled before Claude sees anything.")
cands = followup.select_candidates(limit=50)
table([{"Donor": c["name"], "Reason": c["reason"], "Owner": c["staff_name"]} for c in cands[:8]])
st.caption(f"{len(cands)} donors qualify today; the first 8 are shown. Karen Ridley is not among them.")

st.subheader("2 · Claude drafts, 3 · a check step catches errors")
c = cands[0]
role = db.one("select role from staff where id=?", (c["staff_id"],))["role"]
vendor = followup.Letter(subject="A note", body=(  # the vendor prompt's pattern, applied to the same donor
    f"Dear {c['facts']['first_name']},\n\nThank you for your generous recent gift of ${c['facts']['amount']:,.2f}, "
    f"and for everything you have given in total. Thanks to you, little Sipho now has new shoes and is thriving at "
    f"Brightwater. Would you consider doubling your gift this Christmas?\n\nWith gratitude,"))
fixed = followup.offline_letter(c, role)


def verdict(problems):
    if problems:
        st.error("Check step: blocked. " + "; ".join(problems))
    else:
        st.success("Check step: passed")


a, b = st.columns(2)
with a:
    st.markdown("**A vendor-style letter**")
    st.text(vendor.body)
    verdict(followup.validate(c, vendor))
with b:
    st.markdown("**The fixed flow's letter**")
    st.text(fixed.body)
    verdict(followup.validate(c, fixed))

st.subheader("4 · A person sends")
st.write('Every reply ends: "A staff member still reviews every letter before it is sent." The flow never sends '
         "anything itself.")
x, y, _ = st.columns([1, 1, 4])
if x.button("Approve", type="primary"):
    st.success("Approved by staff. Only now would it go to the outbox.")
if y.button("Reject"):
    st.info("Rejected. Nothing is sent.")

st.subheader("Weeks 3-4 · Prove it is worth it, and that people use it")
p = value.monthly_projection()
k = st.columns(3)
k[0].metric("Letters a month (4 staff)", p["letters"])
k[1].metric("Claude cost a month", f"${p['claude_usd']:,.2f}")
k[2].metric("Staff time saved a month", f"${p['staff_time_saved_usd']:,}")
st.caption("PM learners build the value case, user testing and adoption report from their own flow's usage and cost "
           "logs, in a spreadsheet. The Full Stack track computes the same numbers in code.")
