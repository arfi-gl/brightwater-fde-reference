"""Week 1 style: tests that pin down the vendor's defects before anyone fixes them.
They PASS while the defects exist, so they document behaviour rather than gate releases."""
from bw import db
from week01_vendor_followup.app import get_candidates


def test_vendor_suggests_do_not_contact_donors():
    ids = {c["id"] for c in get_candidates(limit=50)}
    dnc = {r["id"] for r in db.query("select id from donors where do_not_contact")}
    assert ids & dnc


def test_vendor_counts_failed_gifts_in_lifetime():
    row = db.one("""select d.id from donors d join gifts g on g.donor_id=d.id and g.status='failed' limit 1""")
    total_all = db.one("select sum(amount) s from gifts where donor_id=%s", (row["id"],))["s"]
    total_ok = db.one("select sum(amount) s from gifts where donor_id=%s and status='posted'", (row["id"],))["s"]
    assert total_all > total_ok
