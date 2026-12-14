"""Brightwater persona chat (Streamlit). GL hosts one copy for all learners.

Run:  streamlit run personas/app.py
Secrets: ANTHROPIC_API_KEY (GL's key, with SPEND_CAP_USD set), DATABASE_URL (for the call log).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # streamlit run puts only this folder on the path

import streamlit as st

from personas import chat

st.set_page_config(page_title="Brightwater: talk to the team", layout="centered")
st.title("Brightwater: talk to the team")

options = chat.personas()
persona = st.selectbox("Who are you meeting?", list(options), format_func=lambda k: k.replace("_", " ").title())
learner = st.text_input("Your name (appears on the transcript)")

key = f"history_{persona}"
if key not in st.session_state:
    st.session_state[key] = [{"role": "assistant", "content": chat.opening_line(persona)}]
history = st.session_state[key]

for m in history:
    with st.chat_message(m["role"]):
        st.write(m["content"])

if prompt := st.chat_input("Ask a question", disabled=not learner):
    history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)
    # the API needs the conversation to start with the learner, so the opening line is folded into context
    api_history = [{"role": "user", "content": f"(The interview starts. You opened with: {history[0]['content']})"},
                   {"role": "assistant", "content": history[0]["content"]}] + history[1:]
    answer = chat.reply(persona, api_history)
    history.append({"role": "assistant", "content": answer})
    with st.chat_message("assistant"):
        st.write(answer)

if learner and len(history) > 1:
    st.download_button("Download transcript", chat.transcript(persona, learner, history),
                       file_name=f"interview_{persona}.md", mime="text/markdown")
if not learner:
    st.caption("Enter your name to start. Your transcript is part of the Week 1 deliverable.")
