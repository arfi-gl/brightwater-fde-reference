"""Steps 2 and 3: draft with Claude against a schema, then validate with plain code.

Fixes vendor defects 7 and 8: the model only sees verified facts, may not invent children
or stories, returns structured output, and every draft is checked before a human sees it.
"""
import re

from pydantic import BaseModel, Field

from bw import db, llm
from week02_workflow.selection import Candidate


class Letter(BaseModel):
    subject: str = Field(description="Email subject line, under 70 characters")
    body: str = Field(description="Letter body, 80-220 words, plain text, signed by the staff member")
    amounts_mentioned: list[float] = Field(description="Every dollar amount that appears in the body")
    facts_used: list[str] = Field(description="Which provided facts the letter relies on")


SYSTEM = """You draft short donor follow-up letters for Brightwater Children's Trust, a children's home in Eswatini.
A staff member will review every draft before anything is sent.

Rules:
- Use only the facts provided. Never invent gifts, amounts, dates, events or children.
- Never name or describe an individual child. Speak about the children's home in general.
- Only mention a dollar amount if it is in the facts, and list it in amounts_mentioned.
- Do not ask for money in a thank-you or a payment-issue letter.
- For RECURRING_FAILED: do not thank them for the failed payment; kindly say the payment did not go through and
  offer help updating details. No guilt.
- Warm, plain, specific. 80-220 words. Sign with the staff member's name and role exactly as given."""

TEMPLATES = {
    "THANK_YOU_MISSING": "Thank them for their gift of ${amount:,.0f} received on {date}.",
    "RECURRING_FAILED": "Their ${amount:,.0f} monthly sponsorship payment has not gone through since {date}.",
    "LAPSED_MAJOR": "Re-connect personally; they have been a generous supporter. Suggest a short call. No ask.",
    "UPCOMING_ASK": "Warm check-in ahead of a conversation planned for around {date}. Do not state the ask amount.",
}


def build_prompt(c: Candidate, staff_role: str) -> str:
    f = c.facts
    return (f"Reason: {c.reason_code}\nInstruction: {TEMPLATES[c.reason_code].format(**f)}\n"
            f"Donor first name: {f['first_name']}\nDonor last name: {f['last_name']}\n"
            f"Monthly child sponsor: {'yes' if f['sponsor'] else 'no'}\n"
            f"Sign as: {c.staff_name}, {staff_role}\n")


def offline_letter(c: Candidate, staff_role: str) -> Letter:
    f = c.facts
    opening = {
        "THANK_YOU_MISSING": f"Thank you so much for your generous gift of ${f['amount']:,.0f}. It arrived on "
                             f"{f['date']} and is already at work caring for the children in our homes.",
        "RECURRING_FAILED": "I wanted to let you know that your recent monthly sponsorship payment did not go "
                            "through. This happens, often when a card is renewed, and it is easy to fix.",
        "LAPSED_MAJOR": "It has been a while since we last spoke, and I wanted to say how much your support has "
                        "meant to everyone at Brightwater this year.",
        "UPCOMING_ASK": "I hope you are well. I would love to catch up soon and share what has been happening "
                        "at Brightwater this year.",
    }[c.reason_code]
    body = (f"Dear {f['first_name']},\n\n{opening} The aunties and staff tell me every week how much a steady "
            f"home, good meals and a safe place to play change a child's day. None of that happens without "
            f"friends like you.\n\nIf it would help, I am happy to set up a short call at a time that suits you.\n\n"
            f"With warm thanks,\n{c.staff_name}\n{staff_role}, Brightwater Children's Trust")
    amounts = [f["amount"]] if c.reason_code == "THANK_YOU_MISSING" else []
    return Letter(subject={"THANK_YOU_MISSING": "Thank you from Brightwater",
                           "RECURRING_FAILED": "A quick note about your sponsorship",
                           "LAPSED_MAJOR": "Thinking of you at Brightwater",
                           "UPCOMING_ASK": "Catching up from Brightwater"}[c.reason_code],
                  body=body, amounts_mentioned=amounts, facts_used=[c.reason_code])


def draft(c: Candidate, staff_role: str, run_id: str | None = None, feedback: str | None = None) -> Letter:
    prompt = build_prompt(c, staff_role)
    if feedback:
        prompt += f"\nA previous draft failed these checks, fix them: {feedback}\n"
    return llm.parse("workflow_draft", SYSTEM, prompt, Letter, run_id=run_id,
                     offline=lambda: offline_letter(c, staff_role))


_child_names: set[str] | None = None


def child_names() -> set[str]:
    global _child_names
    if _child_names is None:
        _child_names = {r["first_name"].lower() for r in db.query("select first_name from children")}
    return _child_names


AMOUNT_RE = re.compile(r"\$\s?([0-9][0-9,]*(?:\.[0-9]{2})?)")


def validate(c: Candidate, letter: Letter) -> list[str]:
    """Return a list of problems; empty means the draft may go to the review queue."""
    problems = []
    body = letter.body
    words = len(body.split())
    if not 60 <= words <= 260:
        problems.append(f"length {words} words (want 80-220)")
    if len(letter.subject) > 80:
        problems.append("subject too long")
    if re.search(r"\[[^\]]+\]|\{[^}]+\}|<[^>]+>", body):
        problems.append("unfilled placeholder")
    allowed = {round(c.facts["amount"], 0)} if c.reason_code == "THANK_YOU_MISSING" else set()
    if c.reason_code == "RECURRING_FAILED":
        allowed.add(round(c.facts["amount"], 0))
    for m in AMOUNT_RE.findall(body):
        if round(float(m.replace(",", "")), 0) not in allowed:
            problems.append(f"amount ${m} is not a verified fact")
    if c.staff_name not in body:
        problems.append("not signed by the portfolio owner")
    lowered = re.findall(r"[a-z]+", body.lower())
    named = child_names() & set(lowered)
    if named:
        problems.append(f"mentions a child's name: {', '.join(sorted(named))}")
    if c.reason_code == "RECURRING_FAILED" and re.search(r"thank you for your (recent )?(gift|payment|donation)",
                                                          body.lower()):
        problems.append("thanks the donor for a payment that failed")
    if c.reason_code in ("THANK_YOU_MISSING", "RECURRING_FAILED") and re.search(
            r"(consider|increase|double|another gift|give again)", body.lower()):
        problems.append("asks for money in a thank-you or payment letter")
    return problems
