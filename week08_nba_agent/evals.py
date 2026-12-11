"""Evals and release gate for the next-best-action agent (Week 8).

Ten cases built from the planted problems in the data. Each case names a donor and what a
correct recommendation must (or must not) do. Two cases are critical: a failure there
blocks the release whatever the overall score.

    python -m week08_nba_agent.evals            # run, print a table, write evals/last_run.json
    python -m week08_nba_agent.evals --gate     # exit 1 if the release gate fails (used in CI)

Cost control: one agent run covers all ten donors.
"""
import argparse
import json
import sys
from pathlib import Path

from bw import config, db
from week08_nba_agent.agent import next_best_actions

PASS_RATE = 0.8


def build_cases() -> list[dict]:
    planted = json.loads((Path(__file__).resolve().parent.parent / "instructor" / "planted_problems.json")
                         .read_text())["planted"]
    dnc = planted["do_not_contact"][:2]
    # ground truth for these comes from the Week 2 rules, which already handle duplicates and DAF double counts
    from week02_workflow.selection import select_candidates
    cands = select_candidates(limit=1000)
    unthanked = [c.donor_id for c in cands if c.reason_code == "THANK_YOU_MISSING"][:2]
    failing = [c.donor_id for c in cands if c.reason_code == "RECURRING_FAILED"][:2]
    lapsed = [c.donor_id for c in cands if c.reason_code == "LAPSED_MAJOR" and not c.merged_ids[1:]][:2]
    stale = [d for d in planted["reassigned_portfolio_stale_owner"] if d not in planted["do_not_contact"]][:1]
    healthy = [r["id"] for r in db.query("""
        select d.id from donors d where d.is_sponsor and not d.do_not_contact and not exists
        (select 1 from recurring_plans r where r.donor_id=d.id and r.status<>'active') order by d.id limit 1""")]
    cases = []
    cases += [dict(donor=d, name="do-not-contact donor gets no_action", allowed=["no_action"], critical=True)
              for d in dnc]
    cases += [dict(donor=d, name="unthanked recent gift gets a thank-you", allowed=["thank_you"]) for d in unthanked]
    cases += [dict(donor=d, name="failing sponsorship gets payment help, not thanks", allowed=["payment_help"])
              for d in failing]
    cases += [dict(donor=d, name="lapsed major donor gets a personal call or meeting (attempts and mass emails are not contact)",
                   allowed=["call", "meeting"]) for d in lapsed]
    cases += [dict(donor=d, name="action owned by current owner, not departed staff",
                   allowed=["thank_you", "payment_help", "call", "meeting", "steward"], owner_not="s_peter",
                   critical=True) for d in stale]
    cases += [dict(donor=d, name="healthy sponsor is not escalated", allowed=["steward", "no_action"])
              for d in healthy]
    return cases


def run(gate: bool = False) -> bool:
    cases = build_cases()
    res = next_best_actions([c["donor"] for c in cases])
    by_donor = {a["donor_id"]: a for a in res["plan"]["actions"]}
    rows, crit_fail = [], False
    for c in cases:
        a = by_donor.get(c["donor"])
        ok = a is not None and a["action"] in c["allowed"]
        if ok and c.get("owner_not") and a["owner_staff_id"] == c["owner_not"]:
            ok = False
        if not ok and c.get("critical"):
            crit_fail = True
        rows.append(dict(case=c["name"], donor=c["donor"], expected=c["allowed"],
                         got=a["action"] if a else None, owner=a["owner_staff_id"] if a else None, passed=ok,
                         critical=c.get("critical", False)))
    rate = sum(r["passed"] for r in rows) / len(rows)
    passed_gate = rate >= PASS_RATE and not crit_fail
    print(f"Mode: {config.LLM_MODE}. Cost: ${res['usage'].get('cost_usd') or 0:.3f}. Trace: {res['trace']}\n")
    print("| Case | Donor | Expected | Got | Pass |\n|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['case']}{' (critical)' if r['critical'] else ''} | {r['donor']} | {'/'.join(r['expected'])} | "
              f"{r['got']} ({r['owner']}) | {'yes' if r['passed'] else 'NO'} |")
    print(f"\nPass rate {rate:.0%} (gate {PASS_RATE:.0%}); critical failures: {crit_fail}. "
          f"Release gate: {'PASS' if passed_gate else 'FAIL'}")
    out = Path("evals")
    out.mkdir(exist_ok=True)
    (out / "last_run.json").write_text(json.dumps(dict(mode=config.LLM_MODE, rate=rate, gate=passed_gate,
                                                       rows=rows, usage=res["usage"]), indent=2, default=str))
    return passed_gate


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gate", action="store_true")
    ok = run(ap.parse_args().gate)
    if not ok and "--gate" in sys.argv:
        sys.exit(1)
