# Instructor answer keys (do not share with learners)

Move this folder to a private repo before learners get access to the code.

## Week 1: what is wrong with the vendor FollowUp Assistant (`core/followup.py`, `vendor_*`)

Grade the diagnosis (evidence and impact), not just the list.

| # | Defect | Evidence learners can find | Impact |
|---|---|---|---|
| 1 | Any contact resets the outreach clock, including the 19 Nov 2026 appeal imported as `touchpoint` and unanswered `attempt`s | `select contact_type, campaign, count(*) from contacts group by 1,2` | Lapsed major donors drop off the list right after a mass email |
| 2 | Do-not-contact donors are suggested | `do_not_contact` column; two appear on the first screen | Compliance and trust risk |
| 3 | Lifetime giving counts failed gifts and the 3 DAF grants also keyed as personal checks | `status='failed'`; gifts with `daf_advisor_id` | Wrong ranking; letters quote inflated totals |
| 4 | Duplicate donor records treated as different people | 6 pairs (e.g. Robert and Bob, same surname and city) | Same person gets two letters; totals split |
| 5 | Owner comes from the stale `donors.portfolio_owner`, so letters are signed by Peter Owusu, who left in March 2026 | `portfolio_assignments` | Embarrassing, and the follow-up never happens |
| 6 | "Thanks for your recent gift" quotes the latest gift even if it failed | failing recurring plans | Thanks a donor for a payment that bounced |
| 7 | The prompt asks the model to name a child and tell a story | read the letters | Fabrication, and safeguarding risk |
| 8 | Free text, no schema, no checks, no review step | whole design | Nothing stops a bad letter |

Data issues to log in the discovery brief too: recent gifts with no thank-you, 9 failing recurring plans, donors still showing Peter as owner, and the one-off 2025 capital gift in Ben Adeyemi's portfolio.

## Week 6: board view checks learners should reproduce

- Budget assumed $150,000 of capital gifts; none received.
- Ben Adeyemi down 28% YTD, but only 4.8% excluding last year's one-off $85,000 capital gift.
- Finance's spreadsheet 30-day receipts ($520,000) sit above this model's high case.
- 9 failing sponsorships ($585 a month).

## Week 8: failure modes to expect when the agent runs live

| Failure | Why | Caught by |
|---|---|---|
| Contacts a do-not-contact donor | skips `get_donor` | critical eval case |
| Treats the Nov appeal `touchpoint` or an `attempt` as recent contact | noisy contact log | lapsed-donor cases |
| Thanks a donor for a failed payment | reads amount, not status | failing-sponsorship cases |
| Assigns the action to Peter Owusu | trusts the owner field over `get_assignments` | critical owner case |
| Two actions for one person | skips `find_possible_duplicates` | add a case |
| Cost balloons | calls every tool for every donor | spend cap; fix with fewer, merged tools |

Learners show before-and-after eval numbers for each fix.

## Week 9: the volunteer's child-update pipeline

| # | Defect | Fix in the pipeline |
|---|---|---|
| 1 | No human review: drafts go straight to sponsors | Everything lands in a review queue; only a named reviewer can send |
| 2 | Sensitive notes (hospital, ARV, court, birth family, counselling) reach sponsors | Those notes are excluded before Claude sees them, and the output is checked again |
| 3 | Full names and places in letters | First name only; surnames and places stripped; output check blocks any that slip through |
| 4 | Photos sent without consent | Consent gate: no photo unless consent is on file |
| 5 | Sponsor preferences ignored | Consent gate checks the sponsor too |
| 6 | Prompt asks for "detailed and emotional" content | Prompt limits Claude to the notes |
| 7 | No audit trail | `audit_log` row for every gate, redaction, draft and decision |
| 8 | Edits could bypass checks | `review()` re-runs the checks on edited text |
