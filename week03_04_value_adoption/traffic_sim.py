"""Week 3 UAT: simulated staff traffic against the deployed workflow API.

Four personas use the review screen over N working days. Behaviour is seeded so every
learner gets comparable data, and a hard cap on drafts keeps Claude spend small.

    python -m week03_04_value_adoption.traffic_sim --days 10 --max-drafts 40
    API_URL=https://<your-app>.onrender.com APP_TOKEN=... python -m ...  # against Render

If DATABASE_URL is reachable, timestamps are spread over the simulated days afterwards so
the adoption dashboard looks like real usage.
"""
import argparse
import os
import random
from datetime import datetime, timedelta, timezone

import httpx

PERSONAS = {
    # name: (staff_id, chance of using the app on a given day, approve, edit, reject, typical rating, feedback)
    "Carla Mendes": ("s_carla", 0.9, 0.65, 0.30, 0.05, 4, ["Good start, softened the opening.", ""]),
    "Ben Adeyemi": ("s_ben", 0.5, 0.40, 0.25, 0.35, 3, ["Too formal for my donors.", "Wrong tone for a long-time friend."]),
    "Grace Liu": ("s_grace", 0.25, 0.70, 0.20, 0.10, 4, ["Fine, but I'd rather phone sponsors.", ""]),
    "Luke Harmon": ("s_luke", 0.3, 0.0, 0.0, 0.0, 0, [""]),   # looks, never reviews
}


def main(days: int, max_drafts: int, seed: int = 7):
    rnd = random.Random(seed)
    base = os.getenv("API_URL", "http://localhost:8000")
    h = {"x-token": os.getenv("APP_TOKEN", "dev-token")}
    c = httpx.Client(base_url=base, headers=h, timeout=180)
    made = 0
    log = []
    start = datetime.now(timezone.utc) - timedelta(days=days)
    for day in range(days):
        for name, (sid, p_use, p_ok, p_edit, p_rej, rating, fb) in PERSONAS.items():
            if rnd.random() > p_use * (0.85 ** day if name == "Grace Liu" else 1):
                continue
            c.post("/events", json={"user": name, "event": "queue_viewed", "detail": {"sim_day": day}})
            log.append(("event", None, name, day))
            if p_ok == 0:
                continue
            queue = c.get("/queue", params={"staff_id": sid}).json()
            if not queue and made < max_drafts:
                n = min(4, max_drafts - made)
                r = c.post("/runs", json={"staff_id": sid, "limit": n, "requested_by": name}).json()
                made += r["selected"]
                log.append(("run", r["run_id"], name, day))
                queue = c.get("/queue", params={"staff_id": sid}).json()
            for d in queue[: rnd.randint(1, 4)]:
                x = rnd.random()
                action = "approve" if x < p_ok else "edit" if x < p_ok + p_edit else "reject"
                body = d["body"].replace("I wanted", "I just wanted") if action == "edit" else None
                c.post(f"/drafts/{d['id']}/review", json={
                    "action": action, "reviewer": name, "body": body,
                    "rating": max(1, min(5, rating + rnd.choice([-1, 0, 0, 1]) - (action == "reject"))),
                    "feedback": rnd.choice(fb) or None})
                log.append(("review", d["id"], name, day))
    print(f"Simulated {days} days: {made} drafts generated, {sum(1 for l in log if l[0] == 'review')} reviews")
    backdate(log, start)


def backdate(log, start):
    try:
        from bw import db
        for kind, ref, name, day in log:
            ts = start + timedelta(days=day, hours=9 + random.random() * 8)
            if kind == "review":
                db.execute("update drafts set reviewed_at=%s, created_at=least(created_at, %s - interval '20 hours') "
                           "where id=%s", (ts, ts, ref))
            if kind == "run":
                db.execute("update drafts set created_at=%s where run_id=%s", (ts, ref))
                db.execute("update runs set ts=%s where id=%s", (ts, ref))
        # spread events over the same days, in insertion order
        ev = db.query("select id, user_name from app_events where ts > now() - interval '1 hour' order by ts")
        per_user = {}
        for e in ev:
            per_user.setdefault(e["user_name"], []).append(e["id"])
        for user, ids in per_user.items():
            days = sorted(d for k, _, n, d in log if n == user) or [0]
            for i, eid in enumerate(ids):
                d = days[min(int(i * len(days) / len(ids)), len(days) - 1)]
                db.execute("update app_events set ts=%s where id=%s",
                           (start + timedelta(days=d, hours=9 + i % 8), eid))
        print("Timestamps spread over the simulated days.")
    except Exception as e:  # deployed DB not reachable from here: fine, data is still real-time
        print("Skipped backdating:", e)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=10)
    ap.add_argument("--max-drafts", type=int, default=40)
    a = ap.parse_args()
    main(a.days, a.max_drafts)
