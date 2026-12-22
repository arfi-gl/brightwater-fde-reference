import streamlit as st

from core import db, llm, nba
from core.ui import setup, table
from core.teaching import how_taught

setup("Next best action agent", "Week 8 · an agent that chooses its own steps",
      "Claude decides which read-only CRM tools to call, and when it has enough evidence, then recommends one action "
      "per donor. Because it is free to reason, it can also be wrong, so a 10-case eval gates every release.")
how_taught("fs5")
if not llm.live():
    st.caption("Offline, the agent is replaced by the Week 2 rules, so the evals pass. With a key, the real agent runs "
               f"on {llm.MODEL_LARGE} and you can watch where it slips.")

tab1, tab2 = st.tabs(["Ask the agent", "Evals and release gate"])
with tab1:
    donors = db.rows("select id, first_name || ' ' || last_name name from donors where donor_type='individual' "
                     "order by id limit 200")
    pick = st.multiselect("Donors", donors, default=donors[:3], format_func=lambda d: f"{d['name']} ({d['id']})",
                          max_selections=5)
    if st.button("Recommend", type="primary") and pick:
        with st.spinner("Agent working..."):
            r = nba.next_best_actions([d["id"] for d in pick])
        table([a.model_dump() | {"evidence": "; ".join(a.evidence)} for a in r["plan"].actions])
        with st.expander(f"Tool calls ({len(r['steps'])})"):
            table(r["steps"])
with tab2:
    if st.button("Run evals"):
        e = nba.run_evals()
        st.metric("Release gate", "PASS" if e["gate"] else "FAIL",
                  f"{e['pass_rate']:.0%} pass rate (needs {nba.PASS_RATE:.0%}, no critical failures)")
        table(e["rows"])
