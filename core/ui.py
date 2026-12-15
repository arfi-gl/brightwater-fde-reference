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
