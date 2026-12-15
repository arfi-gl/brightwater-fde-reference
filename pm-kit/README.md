# Brightwater PM kit: the Agentic AI PM running project in Langflow

The PM track's version of the Brightwater running project. PM learners never write code: they test, fix and
deploy Langflow flows, with Claude as their helper. It uses the same seeded data and the same planted problems
as the Full Stack app in this repo (`core/data.py`).

Brightwater Children's Trust and Ledgerline are **fictional**. All donors, gifts, children and tickets are synthetic.

## What is in it

| Folder / file | Week | What it is |
|---|---|---|
| `flows/w1_vendor_followup_assistant.json` | 1 | The vendor's FollowUp Assistant, with 8 planted defects. Learners use it and write a defect list |
| `flows/w2_followups_fixed_steps.json` | 2 | Reference fix: rules pick donors, Claude drafts, a second step checks, a person sends |
| `flows/w5_followup_agent.json` | 5A | Reference agent with two tools (read donor data, save a draft as pending). The database stops it approving anything |
| `week5-child-updates/` | 5B | Run logs and incidents from the vendor's live child-update pipeline, for the readiness review |
| `flows/capstone_ledgerline_triage.json`, `capstone/` | 6 | The inherited support-triage flow and its tickets, accounts and logs |
| `supabase/brightwater_pm.sql` | all | Brightwater data for Supabase, plus the tracker table and the low-privilege `flow_reader` login |
| `widget-proxy/` | 2, 6 | The chat page and a small relay that keeps the Langflow key off the page |
| `deploy/cloud-run-supabase.md` | all | How learners deploy Langflow on Cloud Run with Supabase |
| `starters/w2_starter_fixed_steps.json` | 2 | Learner starter: the fixed-step layout still running the vendor's query, parser, prompt and temperature, with the check step left as a TODO. Built by `starters/make_starters.py` |
| `starters/w5_starter_agent.json` | 5A | Learner starter: the agent with no tools and no instructions yet |
| `checks/w2_cases.csv`, `checks/w5_cases.csv` | 2, 3, 5 | The 10-case expected-results tables learners use to check their own flow |
| `demos/` | 1, 2, 5 | What the GL hands-on demos use, including `demo_notes.sql` for the Week 5 approval-pattern demo |
| `instructor/pm_answer_keys.md` | all | Answer keys. Move to a private repo before learners get access |

Weeks 3 and 4 (value case, UAT, adoption) use the Week 2 flow's usage and token logs; they need no new flow.

## How learners use it (Dec 14 restructure)

GL hands-on is now short technique demos; learners build each milestone in their 2 project hours. So the
flows in `flows/` are the reference (answer key and demo source), and learners import the starters instead:
the vendor flow as is in Week 1, `starters/w2_starter_fixed_steps.json` in Week 2, and
`starters/w5_starter_agent.json` in Week 5. They check their work against the tables in `checks/`. The demo
defect is the vendor flow's temperature (0.9); see `demos/README.md`.

## How it was checked (14 Dec 2026)

All four flows were imported into Langflow 1.14.0 running on PostgreSQL 16, then run end to end, with a stand-in
for the Claude API. The SQL, prompts, tool wiring and permissions are tested; the quality of Claude's letters is
not, because no Claude key was available. The Week 5 agent's attempt to approve its own draft was refused by
the database. The relay was checked for: wrong flow refused, browser tweaks dropped, staff password, rate limit.

## Rebuilding the files (instructors only)

```bash
python pm-kit/supabase/build_sql.py                 # brightwater_pm.sql
python pm-kit/week5-child-updates/build_logs.py     # Week 5B logs
python pm-kit/capstone/build_capstone.py            # capstone data
python pm-kit/flows/build_flows.py /tmp/all.json    # flows; needs langflow 1.14 installed, see the file
```
