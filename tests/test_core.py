"""Fast checks that run offline (no API key). Run: python -m pytest -q"""
import os
import tempfile

os.environ["BW_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["LLM_MODE"] = "offline"

import pytest  # noqa: E402

from core import board, child_updates, db, followup, nba  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def seeded():
    db.reset()


def test_calibration():
    b = board.board_view()
    assert b["metrics"]["revenue"]["actual"] == 1555618
    assert b["metrics"]["vs_ly_pct"] == 18.6
    ben = next(p for p in b["metrics"]["portfolios"] if p["portfolio"] == "Ben Adeyemi")
    assert ben["change_pct"] == -28.0 and ben["change_ex_capital_pct"] == -4.8


def test_vendor_is_buggy():
    assert any(d["do_not_contact"] for d in followup.vendor_suggestions())


def test_rules_skip_do_not_contact_and_departed_staff():
    cands = followup.select_candidates(limit=1000)
    dnc = {r["id"] for r in db.rows("select id from donors where do_not_contact=1")}
    assert not dnc & {c["donor_id"] for c in cands}
    assert "s_peter" not in {c["staff_id"] for c in cands}


def test_validator_blocks_invented_amounts_and_child_names():
    c = followup.select_candidates(limit=1)[0]
    kid = db.one("select first_name from children")["first_name"]
    bad = followup.Letter(subject="x", body=f"Dear friend, your $99,999 helped {kid}. " + "word " * 80)
    problems = followup.validate(c, bad)
    assert any("amount" in p for p in problems) and any("child" in p for p in problems)


def test_workflow_and_review_write_outbox():
    assert followup.run_workflow("s_carla", 2)["queued"] == 2
    d = db.one("select id from drafts where status='pending'")
    followup.review(d["id"], "approve", "Carla Mendes")
    assert db.one("select count(*) n from outbox")["n"] == 1
    with pytest.raises(ValueError):
        followup.review(d["id"], "approve", "Carla Mendes")


def test_agent_eval_gate_offline():
    assert nba.run_evals()["gate"]


def test_child_updates_never_leak():
    child_updates.run()
    for q in db.rows("select * from child_update_queue"):
        assert not child_updates.SENSITIVE.search(q["draft"])
    assert db.one("select count(*) n from outbox where source='child_update'")["n"] == 0
