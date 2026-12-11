from week02_workflow.drafting import Letter, offline_letter, validate
from week02_workflow.selection import Candidate


def cand(code="THANK_YOU_MISSING", amount=2500.0):
    return Candidate("d1", "Ann Test", "s_carla", "Carla Mendes", code, "reason",
                     dict(amount=amount, date="2026-11-01", first_name="Ann", last_name="Test", sponsor=False,
                          giving_24m=5000))


def test_good_letter_passes():
    c = cand()
    assert validate(c, offline_letter(c, "Major Gifts Officer")) == []


def test_catches_invented_amount():
    c = cand()
    l = offline_letter(c, "Major Gifts Officer")
    l.body = l.body.replace("$2,500", "$25,000")
    assert any("not a verified fact" in p for p in validate(c, l))


def test_catches_child_name():
    c = cand()
    l = offline_letter(c, "Major Gifts Officer")
    l.body += "\nLittle Sipho says hello!"
    assert any("child" in p for p in validate(c, l))


def test_catches_wrong_signature():
    c = cand()
    l = offline_letter(c, "Major Gifts Officer")
    l.body = l.body.replace("Carla Mendes", "Peter Owusu")
    assert "not signed by the portfolio owner" in validate(c, l)


def test_catches_thanks_for_failed_payment():
    c = cand("RECURRING_FAILED", 45)
    l = offline_letter(c, "Sponsorship Coordinator")
    l.body = "Thank you for your recent gift of $45! " + l.body
    assert "thanks the donor for a payment that failed" in validate(c, l)


def test_catches_placeholder():
    c = cand()
    l = Letter(subject="Hi", body="Dear [NAME], " + "word " * 100 + " Carla Mendes", amounts_mentioned=[],
               facts_used=[])
    assert "unfilled placeholder" in validate(c, l)
