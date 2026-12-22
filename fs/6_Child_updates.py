import json

import streamlit as st

from core import child_updates as cu
from core import db
from core.ui import setup, table
from core.teaching import how_taught

setup("Sponsor child updates", "Week 9 · fix what a volunteer built",
      "A volunteer built a weekend pipeline that writes monthly updates about each child and emails them straight to "
      "sponsors. Learners find what is unsafe and rebuild it with consent checks, redaction and staff review.")
how_taught("fs6")

tab1, tab2 = st.tabs(["Volunteer's version (unsafe)", "Fixed pipeline"])
with tab1:
    st.warning("Preview only: shows what the volunteer's pipeline would have emailed. All children are synthetic.",
               icon="⚠️")
    if st.button("Preview 3 updates"):
        for v in cu.volunteer_preview():
            st.markdown(f"**{v['child']}** · photo consent: {'yes' if v['photo_consent'] else 'NO'} · "
                        f"{v['photos']} photos attached")
            st.text(v["draft"])
with tab2:
    st.code("consent gate -> screen + redact notes -> Claude draft -> output check -> staff review -> outbox",
            language=None)
    c1, c2 = st.columns(2)
    reviewer = c1.text_input("Reviewer", "Nomsa Dube")
    if c2.button("Run pipeline (first 10 children)", type="primary"):
        st.toast(f"{cu.run(limit=10)}")
    queue = db.rows("select q.*, k.first_name from child_update_queue q join children k on k.id=q.child_id "
                    "where status in ('pending','blocked') order by q.id")
    st.subheader(f"Review queue ({len(queue)})")
    for q in queue:
        with st.expander(f"{q['first_name']} ({q['child_id']}) · photo {'allowed' if q['photo_allowed'] else 'NOT allowed'}"
                         + (" · BLOCKED" if q["status"] == "blocked" else ""), expanded=q is queue[0]):
            red = json.loads(q["redactions"])
            if red:
                st.caption("Screening: " + "; ".join(f"note {r['note']} {r['action']} ({r['why']})" for r in red))
            draft = st.text_area("Update", q["draft"], height=200, key=f"c{q['id']}")
            if q["status"] == "pending":
                a, b = st.columns(2)
                if a.button("Approve", key=f"ca{q['id']}"):
                    try:
                        cu.review(q["id"], "approve", reviewer, draft)
                        st.rerun()
                    except ValueError as e:
                        st.error(f"Edited draft fails the checks: {e}")
                if b.button("Reject", key=f"cr{q['id']}"):
                    cu.review(q["id"], "reject", reviewer)
                    st.rerun()
    with st.expander("Audit log"):
        table(db.rows("select ts, actor, action, entity_id, detail from audit_log order by id desc limit 50"))
