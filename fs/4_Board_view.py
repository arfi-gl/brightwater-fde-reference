import streamlit as st

from core import board
from core.ui import setup, table
from core.teaching import how_taught

setup("Board view and forecast", "Week 6 · a fixed sequence of steps",
      "Code fetches the numbers, computes the board tables and a 30/60/90-day receipts forecast, and runs checks. "
      "Claude only writes the summary paragraph, from numbers it is given.")
how_taught("fs4")
st.code("fetch -> analyse -> forecast -> check -> summary (skipped if a check blocks) -> report", language=None)

if st.button("Build board view", type="primary") or "board" in st.session_state:
    b = st.session_state.setdefault("board", board.board_view())
    m, f = b["metrics"], b["forecast"]
    st.subheader("Summary")
    st.write(b["summary"] or "Blocked: " + "; ".join(b["issues"]))
    k = st.columns(3)
    k[0].metric("Receipts to date", f"${m['revenue']['actual']:,}", f"{m['vs_ly_pct']}% vs last year")
    k[1].metric("Against budget", f"${m['vs_budget']:,}")
    w30 = f["windows"][30]
    k[2].metric("Next 30 days", f"${w30['low'] / 1000:,.0f}k to ${w30['high'] / 1000:,.0f}k")
    st.subheader("Issues for the board")
    for i in b["issues"]:
        st.markdown(f"- {i}")
    st.subheader("Revenue by line")
    table(m["lines"])
    st.subheader("By portfolio")
    table(m["portfolios"])
    st.subheader("Receipts forecast vs finance's spreadsheet")
    table([{"Window": f"{d} days", **w} for d, w in f["windows"].items()])
    st.caption(f"Expected = recurring giving + probability-weighted pipeline + last year's one-off giving in the same "
               f"window, scaled by this year's growth excluding capital ({f['growth']}x).")
    if st.button("Rebuild"):
        del st.session_state["board"]
        st.rerun()
