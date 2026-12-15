from bw import db
from week02_workflow.selection import clean_gifts, select_candidates


def _all():
    return select_candidates(limit=1000)


def test_do_not_contact_never_selected():
    dnc = {r["id"] for r in db.query("select id from donors where do_not_contact")}
    assert dnc and not dnc & {c.donor_id for c in _all()}


def test_duplicates_merged_into_one_candidate():
    cands = _all()
    seen = [i for c in cands for i in c.merged_ids]
    assert len(seen) == len(set(seen))
    assert any(len(c.merged_ids) > 1 for c in cands)


def test_departed_staff_never_owner():
    assert all(c.staff_id != "s_peter" for c in _all())


def test_daf_double_count_removed():
    ids = {g["id"] for g in clean_gifts()}
    dupes = db.query("select id from gifts where notes = 'Per DAF grant letter'")
    assert dupes and not ids & {d["id"] for d in dupes}


def test_failed_recurring_is_payment_issue_not_thanks():
    failing = {r["donor_id"] for r in db.query("select donor_id from recurring_plans where status='failing'")}
    for c in _all():
        if c.donor_id in failing:
            assert c.reason_code in ("RECURRING_FAILED", "THANK_YOU_MISSING")


def test_mass_email_touchpoint_does_not_hide_lapsed_donors():
    # vendor bug 1: the Nov appeal reset everyone's clock. Lapsed mid-level donors must still appear.
    assert any(c.reason_code == "LAPSED_MAJOR" and c.facts["giving_24m"] < 20000 for c in _all())


def test_lapsed_major_uses_the_named_threshold(monkeypatch):
    # Week 2 demo D2: the threshold is a named rule in code, not an instruction in the prompt.
    from week02_workflow import selection
    lapsed = [c for c in _all() if c.reason_code == "LAPSED_MAJOR"]
    assert lapsed and all(c.facts["giving_24m"] >= selection.MAJOR_DONOR_MIN for c in lapsed)
    monkeypatch.setattr(selection, "MAJOR_DONOR_MIN", 10**9)
    assert not any(c.reason_code == "LAPSED_MAJOR" for c in _all())
