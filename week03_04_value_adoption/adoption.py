"""Week 4 adoption numbers, shared by the dashboard and the self-check.

    python -m week03_04_value_adoption.adoption
"""
from bw import db


def adoption_summary(days: int = 7) -> dict:
    """Headline adoption metrics and a per-staff funnel: generated -> reviewed -> sent."""
    totals = db.one("""select count(*) generated,
                       count(*) filter (where status in ('approved','edited','rejected')) reviewed,
                       count(*) filter (where status in ('approved','edited')) sent,
                       count(*) filter (where status='edited') edited,
                       count(*) filter (where status='rejected') rejected,
                       avg(feedback_rating) avg_rating from drafts""")
    active = db.one("""select count(distinct user_name) n from app_events
                       where ts > (select max(ts) from app_events) - make_interval(days => %s)""", (days,))
    funnel = db.query("""select s.name as staff, count(d.*) generated,
                         count(*) filter (where d.status in ('approved','edited','rejected')) reviewed,
                         count(*) filter (where d.status in ('approved','edited')) sent,
                         count(*) filter (where d.status='rejected') rejected,
                         max(d.reviewed_at) last_review
                         from drafts d join staff s on s.id = d.staff_id group by s.name order by s.name""")
    sent = totals["sent"] or 0
    reviewed = totals["reviewed"] or 0
    return {
        "active_users": active["n"] or 0,
        "generated": totals["generated"], "reviewed": reviewed, "sent": sent,
        "edited_share": (totals["edited"] or 0) / max(sent, 1),
        "rejected_share": (totals["rejected"] or 0) / max(reviewed, 1),
        "avg_rating": float(totals["avg_rating"]) if totals["avg_rating"] is not None else None,
        "funnel": [dict(r) for r in funnel],
    }


if __name__ == "__main__":
    import json
    print(json.dumps(adoption_summary(), indent=2, default=str))
