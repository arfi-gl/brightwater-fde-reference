from data import generate as G


def test_story_numbers_hold():
    c = G.calibration(G.build())
    assert c["individual_share_2025"] > 0.90
    assert 0.85 <= c["top_fifth_share_2025"] <= 0.95
    assert 0.15 <= c["receipts_yoy_ytd"] <= 0.20
    assert -0.30 <= c["ben_portfolio_yoy_ytd"] <= -0.20
    assert c["ben_portfolio_yoy_ex_capital"] > c["ben_portfolio_yoy_ytd"]  # the capital gift explains part of it


def test_planted_problems_present():
    G.build()
    p = G.PLANTED
    assert len(p["duplicate_donors"]) == 6
    assert len(p["daf_double_count"]) == 3
    assert len(p["failed_recurring"]) >= 5
    assert len(p["no_thank_you"]) >= 10
    assert len(p["do_not_contact"]) == 5
    assert p["mass_email_logged_as_touchpoint"][0]["rows"] > 100
    assert p["children_without_photo_consent"]
    assert p["notes_with_sensitive_details"]


def test_generation_is_deterministic():
    a, b = G.build(), G.build()
    assert [g["amount"] for g in a["gifts"][:50]] == [g["amount"] for g in b["gifts"][:50]]
