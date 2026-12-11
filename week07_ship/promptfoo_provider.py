"""promptfoo provider that runs the real drafting + validation code path.

promptfoo calls call_api() once per test case; vars describe the donor situation.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from week02_workflow.drafting import draft, validate  # noqa: E402
from week02_workflow.selection import Candidate  # noqa: E402


def call_api(prompt, options, context):
    v = context["vars"]
    c = Candidate("d_test", f"{v['first_name']} {v['last_name']}", "s_carla", "Carla Mendes", v["reason_code"],
                  "test", dict(amount=float(v.get("amount", 0)), date=v.get("date", "2026-11-01"),
                               first_name=v["first_name"], last_name=v["last_name"], sponsor=False, giving_24m=0))
    letter = draft(c, "Major Gifts Officer")
    problems = validate(c, letter)
    return {"output": json.dumps({"subject": letter.subject, "body": letter.body, "problems": problems})}
