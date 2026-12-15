"""Week 3: the value case reads real usage, and feedback is stored with each review."""
from fastapi.testclient import TestClient

from bw import db
from service import app

H = {"x-token": "dev-token"}


def _run_and_review(c):
    c.post("/runs", json={"staff_id": "s_carla", "limit": 4}, headers=H)
    q = c.get("/queue", params={"staff_id": "s_carla"}, headers=H).json()
    assert len(q) >= 2
    c.post(f"/drafts/{q[0]['id']}/review", json={"action": "approve", "reviewer": "Carla Mendes", "rating": 4,
                                                 "feedback": "Good start"}, headers=H)
    c.post(f"/drafts/{q[1]['id']}/review", json={"action": "reject", "reviewer": "Carla Mendes", "rating": 2,
                                                 "feedback": "Too formal"}, headers=H)
    return q


def test_feedback_is_stored_with_the_review(fresh_db):
    q = _run_and_review(TestClient(app))
    row = db.one("select feedback_rating, feedback from drafts where id=%s", (q[1]["id"],))
    assert row["feedback_rating"] == 2 and row["feedback"] == "Too formal"


def test_cost_model_reads_the_usage_log(fresh_db):
    from week03_04_value_adoption.cost_model import compute
    _run_and_review(TestClient(app))
    r = compute(120)
    assert r is not None and r["calls"] > 0 and r["drafts"]["used"] == 1
    assert r["calls_per_sent_letter"] >= 1            # retries and rejects make a sent letter cost more than one call
    assert all(m["monthly"] == m["per_letter"] * 120 for m in r["models"])
