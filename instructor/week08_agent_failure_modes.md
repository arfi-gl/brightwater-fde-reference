# Week 8: what to expect when the next-best-action agent runs live

The agent gets raw CRM reads on purpose. These are the failure modes the evals in `week08_nba_agent/evals.py` are built to catch, and that learners should find in traces:

| Failure | Why it happens | Caught by |
|---|---|---|
| Recommends contacting a do-not-contact donor | skips `get_donor`, or reads it after deciding | critical eval case |
| "Recent contact" taken from the Nov appeal `touchpoint` or an unanswered `attempt` | contact log is noisy | lapsed-donor cases |
| Thanks a donor for a failed sponsorship payment | reads amount, not `status` | failing-sponsorship cases |
| Assigns the action to Peter Owusu | trusts `donors.portfolio_owner` instead of `get_assignments` | critical owner case |
| Two actions for one person (duplicate records) | doesn't call `find_possible_duplicates` | inspect output; add a case |
| Costs balloon on a portfolio run | calls every tool for every donor | `max_budget_usd`, cost in trace; fix with model routing (small model for triage) and fewer tools |

Typical fixes learners make: tighten the system prompt, merge low-level reads into one `donor_summary` tool, route triage to the small model, cache tool results. Each fix should show before-and-after eval numbers, which is the Week 8 deliverable.
