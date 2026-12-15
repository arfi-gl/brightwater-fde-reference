"""Week 4: adoption numbers add up."""
from fastapi.testclient import TestClient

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


def test_adoption_summary_adds_up(fresh_db):
    from week03_04_value_adoption.adoption import adoption_summary
    c = TestClient(app)
    _run_and_review(c)
    c.post("/events", json={"user": "Carla Mendes", "event": "queue_viewed"}, headers=H)
    s = adoption_summary()
    assert s["sent"] == 1 and s["reviewed"] == 2 and s["rejected_share"] == 0.5
    assert s["active_users"] >= 1
    carla = next(f for f in s["funnel"] if f["staff"] == "Carla Mendes")
    assert carla["generated"] >= carla["reviewed"] >= carla["sent"] == 1
