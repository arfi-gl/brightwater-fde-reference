"""Brightwater persona chat: a text conversation with a Brightwater staff member.

Each persona is a Markdown sheet in this folder. The sheet is the persona's only source of facts, and
its "Reveals only when asked" section is what makes the interview a skill: vague questions get vague
answers. Every call goes through bw.llm, so it is logged and spend-capped like the rest of the build.
"""
import re
from datetime import datetime, timezone
from pathlib import Path

from bw import config, llm

HERE = Path(__file__).resolve().parent
MAX_LEARNER_TURNS = 30

FRAME = """You are playing {name} in a role-play interview that is part of professional training.
Everything you know is in the persona sheet below. Follow its hard rules exactly.

<persona_sheet>
{sheet}
</persona_sheet>

Reply only as {name}, in plain conversational sentences, with no headings, lists or stage directions."""


def personas() -> dict[str, Path]:
    return {p.stem: p for p in sorted(HERE.glob("*.md")) if p.stem != "README"}


def persona_name(sheet: str) -> str:
    return sheet.splitlines()[0].lstrip("# ").split(",")[0].strip()


def system_prompt(persona: str) -> str:
    sheet = personas()[persona].read_text()
    return FRAME.format(name=persona_name(sheet), sheet=sheet)


def opening_line(persona: str) -> str:
    sheet = personas()[persona].read_text()
    section = sheet.split("opening ask", 1)[-1].split("\n## ", 1)[0]
    m = re.search(r'"(.+?)"', section, re.S)
    return " ".join(m.group(1).split()) if m else "Hello, thanks for making time."


def reply(persona: str, history: list[dict], run_id: str | None = None) -> str:
    """history: [{"role": "user"|"assistant", "content": str}, ...] ending with the learner's message."""
    learner_turns = sum(1 for m in history if m["role"] == "user")
    if learner_turns > MAX_LEARNER_TURNS:
        return "I'm afraid I have to jump to another call. Send me your notes and we'll pick this up."
    if config.LLM_MODE != "live":
        return "[OFFLINE STAND-IN] That's a good question. Let me think about it and come back to you."
    resp = llm.create("persona_chat", run_id=run_id, max_tokens=400, system=system_prompt(persona),
                      messages=history, output_config={"effort": "low"})
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def transcript(persona: str, learner: str, history: list[dict]) -> str:
    """Markdown transcript the learner attaches to the Week 1 deliverable."""
    name = persona_name(personas()[persona].read_text())
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"# Interview with {name}", "", f"Interviewer: {learner}  ", f"Date: {when}  ",
             f"Mode: {config.LLM_MODE}", ""]
    for m in history:
        who = learner if m["role"] == "user" else name
        lines += [f"**{who}:** {m['content']}", ""]
    return "\n".join(lines)
