"""Staff review queue for sponsor child updates (Week 9). Reads the database directly.

Run:  streamlit run week09_child_updates/review_app.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # streamlit run puts only this folder on the path

import streamlit as st

from bw import db
from week09_child_updates import pipeline

st.set_page_config(page_title="Child updates review", layout="wide")
st.title("Sponsor child updates: staff review")
st.caption("All children, notes and photos in this demo are synthetic.")
reviewer = st.sidebar.selectbox("Reviewer", ["Grace Liu", "Nomsa Dube", "Luke Harmon"])
if st.sidebar.button("Prepare this month's updates"):
    st.sidebar.write(pipeline.run(actor=reviewer))

items = db.query("""select q.*, k.first_name, k.house, d.first_name || ' ' || d.last_name as sponsor
                    from child_update_queue q join children k on k.id=q.child_id
                    join donors d on d.id=q.sponsor_donor_id where q.status in ('pending','blocked')
                    order by q.status desc, q.created_at""")
if not items:
    st.info("Queue is empty. Prepare this month's updates from the sidebar.")
for i, it in enumerate(items):
    with st.expander(f"{it['first_name']} ({it['house']}) to {it['sponsor']} [{it['status']}]", expanded=i == 0):
        left, right = st.columns([2, 1])
        with left:
            if it["status"] == "blocked":
                st.error("Blocked by checks: " + "; ".join(it["gate_result"]["output_problems"]))
            text = st.text_area("Update", it["draft"], height=220, key=f"t{it['id']}")
            for r in it["redactions"]:
                st.caption(f"Note {r['note_id']}: {r['action']} ({r['why']})")
        with right:
            pc = it["gate_result"].get("photo", {})
            if it["photo_path"] and Path(it["photo_path"]).exists():
                st.image(it["photo_path"], caption="Photo (consent on file, location data removed)")
                if pc.get("status") == "unchecked":
                    st.warning(pc["note"])
                elif pc.get("note"):
                    st.caption(f"Photo check: {pc['note']}")
            elif not it["gate_result"]["photos_allowed"]:
                st.warning("No photo consent: text only")
            elif pc.get("status") == "withheld":
                st.warning(pc["note"])
        if it["status"] == "pending":
            c1, c2 = st.columns(2)
            if c1.button("Approve and send", key=f"a{it['id']}"):
                try:
                    pipeline.review(str(it["id"]), "approve", reviewer, text)
                    st.rerun()
                except ValueError as e:
                    st.error(f"Edit failed checks: {e}")
            if c2.button("Reject", key=f"r{it['id']}"):
                pipeline.review(str(it["id"]), "reject", reviewer)
                st.rerun()

st.subheader("Audit log (latest 20)")
st.dataframe(db.query("select ts, actor, action, entity, entity_id from audit_log order by id desc limit 20"),
             width="stretch")
