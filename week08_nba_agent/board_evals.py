"""Accuracy eval for the Week 6 board view agent, run in Week 8 alongside the agent evals.

Board numbers must match the ledger, and Claude's text must only use numbers it was given.
For three month-ends it checks:
  1. revenue actual, budget and last year in the report = the ledger lines summed straight from the database
  2. portfolio totals add up to posted receipts in the database
  3. every number in the narrative appears in the payload the narrator was given
  4. every number in the variance explanation appears in the drill-down results or the checks
Any failure fails the gate: a board pack with one wrong number is a wrong board pack.

    python -m week08_nba_agent.board_evals            # table + evals/board_last_run.json
    python -m week08_nba_agent.board_evals --gate     # exit 1 on any failure (CI)
"""
import argparse
import json
import re
import sys
from pathlib import Path

from bw import config, db
from week06_board_agent.board_agent import board_view, narrative_payload

AS_OF = ["2026-06-30", "2026-09-30", "2026-11-30"]
NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUM.findall(text)}


def ungrounded(text: str, source) -> list[float]:
    """Numbers in text that do not appear in source (ignoring signs, so '-28%' may be written 'down 28%')."""
    allowed = {abs(n) for n in numbers(json.dumps(source, default=str))} | {30, 60, 90}
    return sorted(n for n in numbers(text) if abs(n) not in allowed)


def ledger_totals(as_of: str) -> dict:
    y, m = int(as_of[:4]), int(as_of[5:7])
    q = """select coalesce(sum(amount), 0)::float s from {t} where line like 'rev\\_%%'
           and extract(year from month) = %s and extract(month from month) <= %s"""
    return {"actual": round(db.one(q.format(t="actuals"), (y, m))["s"]),
            "budget": round(db.one(q.format(t="budget"), (y, m))["s"]),
            "last_year": round(db.one(q.format(t="actuals"), (y - 1, m))["s"])}


def evaluate(as_of: str) -> list[dict]:
    s = board_view(as_of)
    if s.get("blocked"):
        return [dict(as_of=as_of, check="report not blocked", passed=False, detail=s["checks"], trace=s["trace"])]
    rows = []

    def add(check, passed, detail=""):
        rows.append(dict(as_of=as_of, check=check, passed=bool(passed), detail=detail, trace=s["trace"]))

    want, got = ledger_totals(as_of), s["metrics"]["revenue"]
    add("revenue totals match the ledger", want == got, {"ledger": want, "report": got})
    posted = round(db.one("""select coalesce(sum(amount), 0)::float s from gifts where status = 'posted'
                             and extract(year from gift_date) = %s and extract(month from gift_date) <= %s""",
                          (int(as_of[:4]), int(as_of[5:7])))["s"])
    ports = sum(p["ytd"] for p in s["metrics"]["portfolios"])
    add("portfolios add up to posted receipts", abs(ports - posted) <= len(s["metrics"]["portfolios"]),
        {"database": posted, "portfolios": ports})
    bad = ungrounded(s["narrative"], narrative_payload(s))
    add("narrative uses only given numbers", not bad, bad)
    ex = s.get("explanation") or {}
    bad = ungrounded(ex.get("text", ""), [ex.get("calls"), s["checks"], s["metrics"]])
    add("explanation uses only drill-down results", not bad, bad)
    return rows


def run(gate: bool = False) -> bool:
    rows = [r for a in AS_OF for r in evaluate(a)]
    ok = all(r["passed"] for r in rows)
    print(f"Mode: {config.LLM_MODE}\n\n| As of | Check | Pass | Detail |\n|---|---|---|---|")
    for r in rows:
        print(f"| {r['as_of']} | {r['check']} | {'yes' if r['passed'] else 'NO'} | "
              f"{'' if r['passed'] else json.dumps(r['detail'], default=str)} |")
    print(f"\nBoard accuracy gate: {'PASS' if ok else 'FAIL'}")
    Path("evals").mkdir(exist_ok=True)
    Path("evals/board_last_run.json").write_text(json.dumps(dict(mode=config.LLM_MODE, gate=ok, rows=rows),
                                                            indent=2, default=str))
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", action="store_true")
    ok = run(ap.parse_args().gate)
    if not ok and "--gate" in sys.argv:
        sys.exit(1)
