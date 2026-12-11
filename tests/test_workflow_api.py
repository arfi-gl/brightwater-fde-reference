from fastapi.testclient import TestClient

from bw import db
from service import app

H = {"x-token": "dev-token"}


def test_auth_required():
    assert TestClient(app).get("/queue").status_code == 401


def test_run_review_send(fresh_db):
    c = TestClient(app)
    r = c.post("/runs", json={"staff_id": "s_carla", "limit": 3}, headers=H).json()
    assert r["queued"] + r["blocked"] == r["selected"] > 0
    assert db.one("select count(*) n from outbox")["n"] == 0          # nothing sent before review
    q = c.get("/queue", params={"staff_id": "s_carla"}, headers=H).json()
    d = next(x for x in q if x["reason_code"] == "THANK_YOU_MISSING")
    assert c.post(f"/drafts/{d['id']}/review", json={"action": "approve", "reviewer": "Carla Mendes"},
                  headers=H).json()["status"] == "approved"
    assert db.one("select count(*) n from outbox")["n"] == 1
    assert db.one("select thank_you_sent_on from gifts where id=%s", (d["facts"]["gift_id"],))["thank_you_sent_on"]
    # cannot review twice
    assert c.post(f"/drafts/{d['id']}/review", json={"action": "approve", "reviewer": "x"}, headers=H).status_code == 409
    # re-running does not re-queue the same donor
    c.post("/runs", json={"staff_id": "s_carla", "limit": 3}, headers=H)
    donors = [x["donor_id"] for x in c.get("/queue", params={"staff_id": "s_carla"}, headers=H).json()]
    assert d["donor_id"] not in donors and len(donors) == len(set(donors))
    assert db.one("select count(*) n from llm_calls where component='workflow_draft'")["n"] > 0
