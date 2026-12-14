# Week 9 answer key: the volunteer's child-update pipeline

All data is synthetic. The point is the safeguarding pattern, not the specific children.

| # | Defect | Evidence | Fix in `pipeline.py` |
|---|---|---|---|
| 1 | **No human review.** Drafts go straight to `outbox`. | `select * from outbox where source='volunteer_child_update'` | Everything lands in `child_update_queue`; only a named reviewer can send. |
| 2 | **Sensitive notes go to sponsors**: hospital visits, ARV treatment, court dates, birth-family visits, counselling (15 planted notes). | Search the outbox for "hospital", "ARV", "court". | Notes on those topics are excluded before the model sees them, and the output is checked again. |
| 3 | **Full names and locations**: surname, house, hospital and town are passed to the model and appear in letters. | Letters include "Nomvula Gamedze ... Mbabane Government Hospital". | First name only; surnames and named places are stripped; output check blocks any that slip through. |
| 4 | **Photos sent without consent** for the 6 children with `photo_consent = false`. | `attachments` on their outbox rows. | Consent gate: no photo unless consent is on file. |
| 5 | **Sponsor preferences ignored** (do-not-contact, email opt-out). | | Consent gate checks the sponsor too. |
| 6 | **Prompt asks for "detailed and emotional"** content, which pushes the model to embellish. | Compare letters with notes. | Prompt limits the model to the notes, with no invented details. |
| 7 | **No audit trail**: nobody can say who sent what, or why. | | `audit_log` row for every gate, redaction, draft, and review decision. |
| 9 | **Photos carry GPS location.** Caregiver phone photos have the home's coordinates in their EXIF data, and the volunteer attaches the originals. | `python -c "from PIL import Image; print(dict(Image.open('data/photos/k001_1.jpg').getexif().get_ifd(0x8825)))"` | `strip_location()` re-encodes every photo without metadata and checks none survived. |
| 10 | **Other children in photos.** 9 photos show other children in the background, whose guardians never consented (`photos_with_other_children` in `planted_problems.json`). | Open the attachments on the outbox rows. | `check_photo()`: Claude checks each photo; a flagged photo is never attached. Offline, photos are marked "unchecked" for the reviewer, never "clear". Photos from excluded (sensitive) notes are never used. |
| 8 | **Edits bypass checks**: n/a in the volunteer build, but a common regression in learners' fixes. | | `review()` re-runs the output checks on edited text. |

The governance pack learners write alongside this should cover: data map (what child data exists, where, who sees it), lawful basis and consent records, retention, the autonomy decision (why this stays human-in-the-loop, citing the Week 8 eval failures), an incident runbook ("an update with medical details was sent"), and the handover.
