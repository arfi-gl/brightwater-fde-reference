import streamlit as st

from core import llm, value
from core.ui import setup, table
from core.teaching import how_taught

setup("Value and adoption", "Weeks 3-4 · prove it is worth it",
      "What does each letter cost, what would a month cost, and are staff actually using it? "
      "Learners replace the assumptions with numbers from their own pilot.")
how_taught("fs3")

c = value.cost_per_letter()
st.subheader("Cost per letter")
st.write(f"From {c['calls']} logged drafting calls ({c['live_calls']} live): about {c['avg_input_tokens']} tokens in "
         f"and {c['avg_output_tokens']} out.")
table([{"Model": m, "Cost per letter": f"${v:.5f}"} for m, v in c["per_letter"].items()])

st.subheader("Monthly projection")
a, b, m = st.columns(3)
staff = a.slider("Staff using it", 1, 10, 4)
per_week = b.slider("Letters per person per week", 1, 50, 15)
model = m.selectbox("Model", list(llm.PRICES))
p = value.monthly_projection(staff, per_week, model)
k = st.columns(3)
k[0].metric("Letters a month", p["letters"])
k[1].metric("Claude cost a month", f"${p['claude_usd']:,.2f}")
k[2].metric("Staff time saved", f"${p['staff_time_saved_usd']:,}")
st.caption(f"Assumes {value.MINUTES_SAVED_PER_LETTER} minutes saved per letter at ${value.HOURLY_COST_USD}/hour, "
           "and free-tier hosting. Both are assumptions to test.")

st.subheader("Adoption")
if st.button("Simulate a 4-week pilot"):
    value.simulate_pilot()
rows = value.adoption()
if rows:
    table(rows)
    st.caption("Look for the person who generates lists but rarely approves anything: that is an adoption problem, "
               "not a model problem.")
else:
    st.write("No usage yet. Draft some letters on the review page, or simulate a pilot.")
