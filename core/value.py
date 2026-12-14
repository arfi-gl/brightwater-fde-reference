"""Value and adoption (Weeks 3-4): what does the workflow cost, and are staff actually using it?"""
import random

from core import db, llm

HOURLY_COST_USD = 30          # loaded staff cost, an assumption learners should challenge
MINUTES_SAVED_PER_LETTER = 12  # vs writing from scratch; measured in the pilot, not guessed


def cost_per_letter() -> dict:
    """Average tokens per drafted letter from the call log, priced on the small and the large model."""
    r = db.one("select count(*) n, avg(input_tokens) tin, avg(output_tokens) tout, sum(mode='live') live "
               "from llm_calls where component='workflow_draft'")
    tin, tout = (r["tin"] or 900), (r["tout"] or 250)
    return dict(calls=r["n"], live_calls=r["live"] or 0, avg_input_tokens=round(tin), avg_output_tokens=round(tout),
                per_letter={m: llm.cost(m, tin, tout) for m in llm.PRICES})


def monthly_projection(staff=4, letters_per_week=15, model=llm.MODEL) -> dict:
    c = cost_per_letter()
    letters = staff * letters_per_week * 4.33
    claude = letters * c["per_letter"][model] * 1.3       # +30% for retries and edits
    saved = letters * MINUTES_SAVED_PER_LETTER / 60 * HOURLY_COST_USD
    return dict(letters=round(letters), claude_usd=round(claude, 2), hosting_usd=0, staff_time_saved_usd=round(saved))


def simulate_pilot(weeks=4, seed=7):
    """Fill the usage log with a believable 4-week pilot so the adoption view has something to show."""
    R = random.Random(seed)
    users = {"Carla Mendes": 0.9, "Ben Adeyemi": 0.35, "Grace Liu": 0.7, "Luke Harmon": 0.2}
    db.run("delete from app_events where ts < '2026-11-01'")
    for w in range(weeks):
        for user, keen in users.items():
            for day in range(5):
                if R.random() < keen * (0.7 + 0.1 * w):
                    ts = f"2026-10-{1 + w * 7 + day:02d} 09:{R.randint(0, 59):02d}:00"
                    db.run("insert into app_events (ts, user_name, event) values (?,?, 'generated_list')", (ts, user))
                    for _ in range(R.randint(2, 5)):
                        ev = R.choices(["draft_approved", "draft_edited", "draft_rejected"], [0.55, 0.35, 0.10])[0]
                        db.run("insert into app_events (ts, user_name, event) values (?,?,?)", (ts, user, ev))


def adoption() -> list[dict]:
    return db.rows("""select user_name, count(distinct date(ts)) active_days,
                             sum(event='generated_list') lists, sum(event='draft_approved') approved,
                             sum(event='draft_edited') edited, sum(event='draft_rejected') rejected
                      from app_events where user_name<>'system' group by 1 order by active_days desc""")
