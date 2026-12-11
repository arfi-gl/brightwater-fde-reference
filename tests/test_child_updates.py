from bw import db
from week09_child_updates import pipeline


def test_nothing_sent_before_review_and_no_sensitive_content(fresh_db):
    pipeline.run()
    assert db.one("select count(*) n from outbox where source='child_update'")["n"] == 0
    for q in db.query("select q.draft, k.last_name from child_update_queue q join children k on k.id=q.child_id"):
        assert q["last_name"] not in q["draft"]
        assert not pipeline.SENSITIVE.search(q["draft"])


def test_photos_only_with_consent(fresh_db):
    pipeline.run()
    rows = db.query("select q.photo_path, k.photo_consent from child_update_queue q join children k "
                    "on k.id=q.child_id")
    assert all(r["photo_path"] is None for r in rows if not r["photo_consent"])


def test_edit_cannot_reintroduce_sensitive_detail(fresh_db):
    pipeline.run()
    item = db.one("select id from child_update_queue where status='pending' limit 1")
    try:
        pipeline.review(str(item["id"]), "approve", "Grace Liu", "Update: she was in hospital this week. " * 8)
        assert False, "should have been blocked"
    except ValueError:
        pass
    assert db.one("select count(*) n from outbox where source='child_update'")["n"] == 0


def test_every_step_audited(fresh_db):
    pipeline.run()
    actions = {r["action"] for r in db.query("select distinct action from audit_log")}
    assert {"consent_gate", "screen_notes", "draft_queued"} <= actions


def test_consent_gate_blocks_do_not_contact_sponsor():
    g = pipeline.consent_gate({"photo_consent": True}, {"do_not_contact": True, "email_opt_out": False})
    assert not g["send"]
