"""Week 3 value case: cost per approved letter from the app's own token logs.

    python -m week03_04_value_adoption.cost_model --letters-per-month 120

Reads llm_calls (every Claude call the workflow made) and drafts (what staff did with
them). Prints a markdown table learners paste into the value case and edit.
"""
import argparse

from bw import config, db

ASSUMPTIONS = {
    "minutes_to_write_manually": 18,     # ask staff in UAT; replace with their number
    "minutes_to_review_draft": 4,
    "staff_cost_per_hour_usd": 32,
    "hosting_usd_per_month": 0,          # free tiers; $7-25 if they move to paid Render/Supabase
}


def compute(letters_per_month: int) -> dict | None:
    """The numbers behind the value case, from the app's own logs. None if nothing is logged yet."""
    calls = db.one("""select count(*) n, avg(input_tokens) tin, avg(output_tokens) tout,
                      bool_or(mode='offline') any_offline, bool_or(mode='live') any_live
                      from llm_calls where component='workflow_draft'""")
    d = db.one("""select count(*) total,
                  count(*) filter (where status in ('approved','edited')) used,
                  count(*) filter (where status='edited') edited,
                  count(*) filter (where status='rejected') rejected,
                  count(*) filter (where status='blocked') blocked from drafts""")
    if not calls["n"]:
        return None
    calls_per_used = calls["n"] / max(d["used"], 1)
    models = []
    for model, (pin, pout) in config.PRICES.items():
        per_call = (float(calls["tin"]) * pin + float(calls["tout"]) * pout) / 1e6
        per_letter = per_call * calls_per_used
        models.append({"model": model, "per_call": per_call, "per_letter": per_letter,
                       "monthly": per_letter * letters_per_month})
    saved_min = ASSUMPTIONS["minutes_to_write_manually"] - ASSUMPTIONS["minutes_to_review_draft"]
    thanks = db.one("""select count(*) n, coalesce(sum((facts->>'amount')::numeric),0) amt from drafts
                       where reason_code='THANK_YOU_MISSING' and status in ('approved','edited')""")
    fails = db.one("""select count(*) n, coalesce(sum((facts->>'amount')::numeric),0)*12 amt from drafts
                      where reason_code='RECURRING_FAILED' and status in ('approved','edited')""")
    return {
        "calls": calls["n"], "avg_input_tokens": float(calls["tin"]), "avg_output_tokens": float(calls["tout"]),
        "any_offline": bool(calls["any_offline"]), "drafts": dict(d), "calls_per_sent_letter": calls_per_used,
        "models": models, "minutes_saved_per_letter": saved_min,
        "hours_saved_per_month": letters_per_month * saved_min / 60,
        "staff_usd_saved_per_month": letters_per_month * saved_min / 60 * ASSUMPTIONS["staff_cost_per_hour_usd"],
        "thanks_sent": thanks["n"], "thanks_amount": float(thanks["amt"]),
        "failed_contacted": fails["n"], "failed_amount_per_year": float(fails["amt"]),
    }


def main(letters_per_month: int):
    r = compute(letters_per_month)
    if r is None:
        print("No workflow calls logged yet. Run the workflow first.")
        return
    d = r["drafts"]
    print("## Follow-up workflow: cost model\n")
    if r["any_offline"]:
        print("> Note: some calls were made in offline mode, so token counts are estimates. "
              "Re-run with a live key before using these numbers.\n")
    print(f"- Claude calls logged: {r['calls']} (avg {r['avg_input_tokens']:.0f} input / "
          f"{r['avg_output_tokens']:.0f} output tokens)")
    print(f"- Drafts: {d['total']} total, {d['used']} sent ({d['edited']} edited), {d['rejected']} rejected, "
          f"{d['blocked']} blocked by checks")
    print(f"- Calls per letter actually sent (includes retries and rejects): {r['calls_per_sent_letter']:.2f}\n")
    print("| Model | Cost per call | Cost per sent letter | Monthly at "
          f"{letters_per_month} letters |\n|---|---|---|---|")
    for m in r["models"]:
        print(f"| {m['model']}{' (default)' if m['model'] == config.CLAUDE_MODEL else ''} | ${m['per_call']:.4f} | "
              f"${m['per_letter']:.4f} | ${m['monthly']:.2f} |")
    print(f"\n**Staff time saved:** {r['minutes_saved_per_letter']} min per letter, about "
          f"{r['hours_saved_per_month']:.0f} hours or ${r['staff_usd_saved_per_month']:,.0f} a month at "
          f"${ASSUMPTIONS['staff_cost_per_hour_usd']}/hour.")
    print("\n**Value beyond savings (fill in from UAT):** unthanked gifts caught, failed sponsorships recovered, "
          "lapsed major donors re-engaged.")
    print(f"- Thank-yous sent for previously unthanked gifts: {r['thanks_sent']} covering ${r['thanks_amount']:,.0f}")
    print(f"- Failed sponsorships contacted: {r['failed_contacted']}, ${r['failed_amount_per_year']:,.0f} a year at risk")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--letters-per-month", type=int, default=120)
    main(ap.parse_args().letters_per_month)
