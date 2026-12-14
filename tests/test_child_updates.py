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


def test_queued_photos_have_no_location_data(fresh_db):
    from PIL import Image
    pipeline.run()
    photos = [r["photo_path"] for r in db.query("select photo_path from child_update_queue where photo_path is not null")]
    assert photos
    for p in photos:
        assert "cleared" in p
        with Image.open(p) as im:
            assert len(im.getexif()) == 0


def test_photos_showing_other_children_are_never_attached(fresh_db, monkeypatch):
    """Stands in for Claude with the answer key, to test the pipeline's handling of a flagged photo."""
    import json
    from pathlib import Path
    planted = json.loads(Path("instructor/planted_problems.json").read_text())["planted"]
    others = {Path(p).name for p in planted["photos_with_other_children"]}
    monkeypatch.setattr(pipeline, "check_photo", lambda path, run_id=None: (
        {"status": "other_children", "note": "x"} if Path(path).name in others else {"status": "clear", "note": "ok"}))
    pipeline.run()
    attached = {Path(r["photo_path"]).name for r in db.query("select photo_path from child_update_queue "
                                                              "where photo_path is not null")}
    assert attached and not attached & others


def test_offline_photo_check_never_says_clear():
    assert pipeline.check_photo("data/photos/k001_1.jpg")["status"] == "unchecked"
