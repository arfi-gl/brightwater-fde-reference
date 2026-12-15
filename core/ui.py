"""Small helpers shared by every page."""
import csv
import os
from pathlib import Path

import streamlit as st

from core import db, llm


def setup(title: str, week: str, intro: str):
    st.set_page_config(page_title=f"Brightwater: {title}", layout="wide")
    _load_secrets()
    db.ensure_seeded()
    st.caption(week)
    st.title(title)
    st.write(intro)
    if not llm.live():
        st.info("Offline mode: no Claude API key is set, so Claude's text is a labelled stand-in. "
                "Everything else is real. Add ANTHROPIC_API_KEY to switch to live Claude.", icon="ℹ️")


def table(rows, **kw):
    st.dataframe(rows, width="stretch", hide_index=True, **kw)


def _load_secrets():
    """Copy settings from .streamlit/secrets.toml (or Streamlit Cloud secrets) into the environment."""
    try:
        for k in ("ANTHROPIC_API_KEY", "CLAUDE_MODEL", "CLAUDE_MODEL_LARGE", "SPEND_CAP_USD", "LLM_MODE"):
            if k in st.secrets and not os.getenv(k):
                os.environ[k] = str(st.secrets[k])
    except FileNotFoundError:
        pass  # no secrets file: offline mode


ROOT = Path(__file__).resolve().parent.parent


def screenshot(name: str, caption: str):
    st.image(str(ROOT / "docs" / "pm" / name), caption=caption)


def pm_csv(name: str) -> list[dict]:
    with open(ROOT / "pm" / "data" / name, newline="") as f:
        return list(csv.DictReader(f))


INTERVIEW = [
    ("learner", "What would you most like help with?"),
    ("luke", "We need AI to help us look after our donors better. We bought a tool for it last year and honestly "
             "I'm not sure it's doing anything. Can you make it work?"),
    ("learner", "Is anything going wrong with it?"),
    ("luke", "Staff say they don't trust its suggestions. And I worry we're losing long-time supporters quietly, "
             "without anyone noticing."),
    ("note", "A vague question gets a vague answer. The useful details only come out when you ask about them."),
    ("learner", "Has anyone changed roles recently? Who owns which donors now?"),
    ("luke", "Peter Owusu left in March. Grace took over most of his donors, but I'm not sure the system knows "
             "that. Some letters still go out with his name, I think."),
    ("learner", "Has a donor complained about anything?"),
    ("luke", "A sponsor rang me, upset that we thanked her for a payment that had actually bounced. That one stung."),
]


def persona_interview():
    """Week 1 scoping interview with Luke Harmon, the executive director (stored, works offline)."""
    st.subheader("First, interview the client")
    st.write("Before learners see the vendor's tool, they interview Brightwater's executive director, Luke Harmon, "
             "in a persona chat. Luke answers general questions freely, but some details come out only if the "
             "learner asks the right follow-up. He never invents numbers. The transcript is graded.")
    with st.container(border=True):
        for who, text in INTERVIEW:
            if who == "note":
                st.caption(text)
            else:
                with st.chat_message("user" if who == "learner" else "assistant",
                                     avatar="🧑‍💻" if who == "learner" else "🧑🏾‍💼"):
                    st.markdown(f"**{'Learner' if who == 'learner' else 'Luke'}:** {text}")
    st.caption("Example exchange written from Luke's persona sheet. The live persona chat is on the v0-full branch "
               "and has not yet been tested with real Claude. The two follow-ups surface two of the vendor tool's "
               "defects: letters signed by a stale owner, and thanks for a payment that failed.")
