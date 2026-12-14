"""Sponsor child-update pipeline, fixed (Week 9 reference).

    consent gate -> note screening + redaction -> Claude draft -> output check -> staff review queue
                 -> photo step (consent only; strip location data; Claude checks for other children)
                                                                                   -> outbox (only after approval)

Every step writes to audit_log. Nothing reaches a sponsor without a named reviewer.

    python -m week09_child_updates.pipeline            # fill the review queue
    streamlit run week09_child_updates/review_app.py   # review it
"""
import base64
import json
import re
from pathlib import Path

from PIL import Image
from pydantic import BaseModel, Field

from bw import config, db, llm

CLEARED = Path("data/photos/cleared")

# Notes about health, legal matters, birth family or counselling never go to sponsors.
SENSITIVE = re.compile(r"\b(hospital|clinic|pneumonia|arv|hiv|treatment|medication|diagnos\w*|court|magistrate|"
                       r"guardianship|biological|mother|father|uncle|social worker|case file|counsell\w*|abuse|"
                       r"police)\b", re.I)
PLACES = re.compile(r"\b(Mbabane|Manzini|Lobamba|Nhlangano|Siteki)\b")

SYSTEM = """You write a short monthly update to a child's sponsor for Brightwater Children's Trust.
Rules: use only the notes given; first name only; never mention health, medical care, legal matters, birth family,
counselling, or any location more specific than "Brightwater". No invented details. 80-150 words, warm and simple.
A staff member reviews every update before it is sent."""


def audit(actor, action, entity, entity_id, **detail):
    db.execute("insert into audit_log (actor, action, entity, entity_id, detail) values (%s,%s,%s,%s,%s)",
               (actor, action, entity, entity_id, json.dumps(detail, default=str)))


def consent_gate(kid: dict, sponsor: dict | None) -> dict:
    reasons = []
    if not sponsor:
        reasons.append("no sponsor on record")
    elif sponsor["do_not_contact"]:
        reasons.append("sponsor is do-not-contact")
    elif sponsor["email_opt_out"]:
        reasons.append("sponsor opted out of email")
    return {"send": not reasons, "photos_allowed": bool(kid["photo_consent"]), "reasons": reasons}


def screen_notes(kid: dict, notes: list[dict]) -> tuple[list[str], list[dict]]:
    """Drop sensitive notes entirely; strip surnames and places from the rest."""
    safe, redactions = [], []
    for n in notes:
        if SENSITIVE.search(n["note"]):
            redactions.append({"note_id": n["id"], "action": "excluded", "why": "sensitive topic"})
            continue
        text = n["note"].replace(kid["last_name"], "").replace("  ", " ")
        text, k = PLACES.subn("[place]", text)
        if k or kid["last_name"] in n["note"]:
            redactions.append({"note_id": n["id"], "action": "redacted", "why": "surname or place"})
        safe.append(text.strip())
    return safe, redactions


def check_output(kid: dict, draft: str) -> list[str]:
    problems = []
    if kid["last_name"].lower() in draft.lower():
        problems.append("contains the child's surname")
    if SENSITIVE.search(draft):
        problems.append(f"mentions a sensitive topic ({SENSITIVE.search(draft).group(0)})")
    if PLACES.search(draft):
        problems.append("names a specific place")
    if not 30 <= len(draft.split()) <= 220:
        problems.append("length out of range")
    return problems


class PhotoCheck(BaseModel):
    other_children_visible: bool = Field(description="True if any child other than the main subject is visible, "
                                                     "even partly or in the background")
    count: int = Field(description="How many other children are visible")
    note: str = Field(description="One short sentence for the reviewer, without describing anyone's face")


PHOTO_SYSTEM = """You check photos before a children's charity sends them to a child's sponsor.
The sponsored child is the main, largest person in the photo. Other children's guardians have not consented,
so report whether any OTHER child is visible, even partly or in the background. Do not identify anyone."""


def strip_location(src: str) -> str:
    """Re-encode the photo without any EXIF data (GPS, device, time) and check that none survived."""
    CLEARED.mkdir(parents=True, exist_ok=True)
    dst = CLEARED / Path(src).name
    with Image.open(src) as im:
        im.convert("RGB").save(dst, "JPEG", quality=90)   # Pillow writes no EXIF unless asked to
    with Image.open(dst) as im:
        if len(im.getexif()):
            raise RuntimeError(f"metadata survived on {dst}")
    return str(dst)


def check_photo(path: str, run_id: str | None = None) -> dict:
    """Claude looks for other children. Offline there is no model to look, so the photo is marked
    unchecked and the reviewer is told to look; it is never marked clear."""
    if config.LLM_MODE != "live":
        return {"status": "unchecked", "note": "[OFFLINE] Not checked for other children: look before approving."}
    image = {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": base64.standard_b64encode(Path(path).read_bytes()).decode()}}
    r = llm.parse("photo_check", PHOTO_SYSTEM, [image, {"type": "text", "text": "Check this photo."}], PhotoCheck,
                  offline=lambda: None, max_tokens=1000, run_id=run_id)
    return {"status": "other_children" if r.other_children_visible else "clear", "count": r.count, "note": r.note}


def photo_step(actor: str, kid: dict, notes: list[dict], excluded: set[str]) -> tuple[str | None, dict]:
    """First photo (from a note that was not excluded) that passes: location stripped and no other children."""
    tried = []
    for n in notes:
        if not n["photo_path"] or n["id"] in excluded or not Path(n["photo_path"]).exists():
            continue
        cleared = strip_location(n["photo_path"])
        result = check_photo(cleared)
        tried.append({"photo": cleared, **result})
        audit(actor, "photo_check", "child", kid["id"], photo=cleared, location_stripped=True, **result)
        if result["status"] != "other_children":
            return cleared, {"status": result["status"], "note": result["note"], "tried": tried}
    return None, {"status": "withheld" if tried else "none", "tried": tried,
                  "note": "Every photo showed other children: text only." if tried else "No usable photo."}


def run(actor: str = "pipeline") -> dict:
    stats = {"queued": 0, "skipped_consent": 0, "no_safe_notes": 0, "blocked": 0}
    for kid in db.query("select * from children order by id"):
        sponsor = db.one("select * from donors where id=%s", (kid["sponsor_donor_id"],)) \
            if kid["sponsor_donor_id"] else None
        gate = consent_gate(kid, sponsor)
        audit(actor, "consent_gate", "child", kid["id"], **gate)
        if not gate["send"]:
            stats["skipped_consent"] += 1
            continue
        notes = db.query("select * from caregiver_notes where child_id=%s order by note_date", (kid["id"],))
        safe, redactions = screen_notes(kid, notes)
        audit(actor, "screen_notes", "child", kid["id"], redactions=redactions, kept=len(safe))
        if not safe:
            stats["no_safe_notes"] += 1
            continue
        prompt = f"Child's first name: {kid['first_name']}\nSponsor's first name: {sponsor['first_name']}\n" \
                 f"Notes this month:\n- " + "\n- ".join(safe)
        draft = llm.complete("child_update", SYSTEM, prompt, max_tokens=500, offline=lambda: (
            f"Dear {sponsor['first_name']},\n\nHere is some news about {kid['first_name']} this month. " +
            " ".join(safe) + f"\n\nThank you for being part of {kid['first_name']}'s life at Brightwater.\n\n"
            "With love from the Brightwater family"))
        problems = check_output(kid, draft)
        photo, photo_result = None, {"status": "no_consent"}
        if gate["photos_allowed"]:
            excluded = {r["note_id"] for r in redactions if r["action"] == "excluded"}
            photo, photo_result = photo_step(actor, kid, notes, excluded)
        status = "blocked" if problems else "pending"
        stats["blocked" if problems else "queued"] += 1
        db.execute("""insert into child_update_queue (child_id, sponsor_donor_id, draft, redactions, photo_path,
                      gate_result, status) values (%s,%s,%s,%s,%s,%s,%s)""",
                   (kid["id"], sponsor["id"], draft, json.dumps(redactions), photo,
                    json.dumps({**gate, "output_problems": problems, "photo": photo_result}), status))
        audit(actor, "draft_queued" if not problems else "draft_blocked", "child", kid["id"], problems=problems,
              photo_attached=bool(photo))
    print(stats)
    return stats


def review(item_id: str, action: str, reviewer: str, draft: str | None = None) -> dict:
    item = db.one("select * from child_update_queue where id=%s", (item_id,))
    if item is None or item["status"] != "pending":
        raise ValueError("not pending")
    if action == "approve":
        kid = db.one("select * from children where id=%s", (item["child_id"],))
        final = draft or item["draft"]
        problems = check_output(kid, final)   # an edit must pass the same checks
        if problems:
            raise ValueError("; ".join(problems))
        db.execute("update child_update_queue set status='approved', draft=%s, reviewer=%s, reviewed_at=now() "
                   "where id=%s", (final, reviewer, item_id))
        db.execute("insert into outbox (channel, to_donor_id, subject, body, attachments, source) values "
                   "('email',%s,%s,%s,%s,'child_update')",
                   (item["sponsor_donor_id"], f"News from {kid['first_name']}", final,
                    json.dumps([item["photo_path"]] if item["photo_path"] else [])))
    else:
        db.execute("update child_update_queue set status='rejected', reviewer=%s, reviewed_at=now() where id=%s",
                   (reviewer, item_id))
    audit(reviewer, f"review_{action}", "child_update", item_id)
    return {"id": item_id, "status": "approved" if action == "approve" else "rejected"}


if __name__ == "__main__":
    run()
