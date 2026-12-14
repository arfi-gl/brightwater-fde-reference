# Week 1 answer key: what is wrong with the vendor FollowUp Assistant

Learners should find most of these by using the deployed app and profiling the data with Claude Code. Grade the diagnosis (evidence + impact), not just the list.

| # | Defect | Where | Evidence learners can find | Impact |
|---|---|---|---|---|
| 1 | Any contact resets the outreach clock, including the 19 Nov 2026 Thanksgiving appeal that was imported as `touchpoint`, and unanswered `attempt`s | `get_candidates`: `max(contact_date)` over all contacts | `select contact_type, campaign, count(*) from contacts group by 1,2` | Lapsed major donors disappear from the list right after a mass email |
| 2 | Do-not-contact and email opt-out donors are suggested | no filter on `do_not_contact` / `email_opt_out` | 5 DNC donors in `donors`, 2 of them major | Compliance and trust risk |
| 3 | Lifetime giving counts failed and refunded gifts, and the 3 DAF grants that were also keyed as personal checks | `sum(amount)` over all gifts | `status='failed'`; gifts with notes "Per DAF grant letter" | Wrong ranking; letters quote inflated totals |
| 4 | Duplicate donor records are treated as different people | no dedupe | 6 pairs (e.g. Robert / Bob with the same surname and city) | Same person can get two letters; totals split |
| 5 | Letters are signed by Peter Owusu, who left in March 2026 | owner from stale `donors.portfolio_owner` | `portfolio_assignments` shows the move to Grace Liu | Embarrassing, and the follow-up never happens |
| 6 | "Thanks for your recent gift" quotes the latest gift even if it failed | `last_gift` ignores `status` | failing recurring plans | Thanks a donor for a payment that bounced |
| 7 | The prompt asks the model to name a child and tell a story about them | `draft_letter` prompt | read the letters: invented children and stories | Fabrication, and safeguarding risk with real children's names |
| 8 | Free-text output, no schema, no validation, and a "Send" button with no review step | whole design | | Nothing stops a bad letter going out |
| 9 | Full donor records and prompts are printed to logs | `print("DRAFTING FOR", ...)` | Render logs | PII in logs |
| 10 | Draft is regenerated for every page load (no caching, no queue) | `home()` | token logs in `llm_calls` | Cost grows with every refresh |

Grading (Week 2 fixes): defects 1-8 are graded; 10 is a bonus. Defect 9 (donor records in the logs) is the hands-on demo defect: logged on screen in Week 1 (D3) and fixed on screen in Week 2 (D1), so it is not graded. The Streamlit review screen is supplied pre-built, so defect 8 is fixed by routing drafts through the review queue, not by building a UI.

Data issues that are not code bugs, which learners should also log in the discovery brief: 14 recent gifts with no thank-you, 9 failing recurring plans, 22 donors still showing Peter as owner, 6 open tasks still owned by Peter, and the one-off 2025 capital gift in Ben Adeyemi's portfolio.

The full list of planted IDs is in `planted_problems.json`, written by `python -m data.seed`.
