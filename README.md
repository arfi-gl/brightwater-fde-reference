# Brightwater: the FDE running project (demo)

This branch is a short pitch of the running project for the JHU x Great Learning Forward Deployed Engineer
programme. It shows **what learners will build**, not the course itself.

## The story

Brightwater Children's Trust is a **fictional** children's home in Eswatini, funded almost entirely by individual
donors. A year ago it paid a vendor for an AI "FollowUp Assistant" to draft thank-you and follow-up letters to
donors. It doesn't work well, and staff have stopped trusting it.

Learners join Brightwater as forward-deployed engineers. They inherit the vendor's tool, find out why it fails,
rebuild it properly, prove it is worth the money, and then build agents on top of it, with safeguards that a
charity working with children needs. All donors, gifts and children are synthetic.

Both tracks use the same story, the same data and the same planted problems. They differ in how they build.

The demo app has one section per track, with a page for each step. Everything works offline.

The project was built backwards: the running project came first, then the lectures and hands-on were set to teach what each milestone needs. Every page has a **Built backwards** panel that lists the JHU lecture chunks (concepts) and Great Learning hands-on demos (techniques) behind what is on screen, taken from the master sheet shared with JHU (`core/teaching.py`).

## Full Stack track: learners write the code

| Week | What learners do | Demo page |
|---|---|---|
| 1 | Interview the client (a persona chat with the executive director), then deploy the vendor's FollowUp Assistant and diagnose its 8 planted defects | Wk 1 · Vendor app |
| 2-3 | Rebuild it as a workflow: rules pick the donors, Claude drafts, code checks, a person approves | Wk 2-3 · Follow-ups review |
| 3-4 | Prove the value: cost per letter, monthly projection, who is really using it | Wk 3-4 · Value and adoption |
| 6 | Board view: income against budget and last year, a 30/60/90-day forecast; Claude only writes the summary | Wk 6 · Board view |
| 8 | A read-only agent that picks its own tools to suggest each donor's next best action, gated by evals | Wk 8 · Next best action |
| 9 | Fix a volunteer's unsafe child-update pipeline: consent, redaction and staff review | Wk 9 · Child updates |

## PM track: learners shape, test and govern, without code

PM learners work in Langflow, a visual flow builder, with Claude as their helper. The demo shows each week with
screenshots of the reference flows, stored results from the 15 Dec reference run, and numbers computed live from
the same data, so it needs no Langflow.

| Week | What learners do | Demo page |
|---|---|---|
| 1 | Interview the client in the same persona chat, then use the vendor's flow as staff would and write the defect list (Karen Ridley, who is do not contact, gets a letter; every letter invents "little Sipho") | Wk 1 · Test the vendor flow |
| 2-4 | Rebuild it as fixed steps: rules choose, Claude drafts, a check step blocks bad letters, a person sends. Then the value case and adoption from the flow's own logs | Wk 2-4 · Fixed steps and value |
| 5A | A small agent that can draft but never approve: when it tries, the database refuses ("permission denied") | Wk 5A · Agent with limits |
| 5B | Readiness review of the vendor's live child-update pipeline from its logs: 23 of 32 updates sent with no review, 7 photos without consent | Wk 5B · Readiness review |
| 6 | Capstone in a new domain: fix a software company's support-triage flow | Wk 6 · Capstone |

![The Week 2 PM flow in Langflow](docs/pm/pm_w2_canvas.png)

## Run the demo

You need Python 3.11 or newer.

```bash
git clone -b demo https://github.com/arfi-gl/brightwater-fde-reference.git
cd brightwater-fde-reference
pip install -r requirements.txt
streamlit run Home.py
```

Your browser opens at http://localhost:8501. The data is built on first run. With no API key the app runs in
**offline mode**: every page works and Claude's text is replaced by a clearly labelled stand-in, so nothing costs
money. To use real Claude, run `export ANTHROPIC_API_KEY=...` before starting the app.

## What is in this branch

```
Home.py        the app's entry point and menu
views/home.py  the overview page
fs/            one page per Full Stack week
pm/            one page per PM week; pm/data/ holds the PM run logs
core/          shared logic: synthetic data, SQLite, Claude calls with an offline stand-in
docs/pm/       screenshots of the PM Langflow flows
```

## The full builds

This branch is deliberately small. The full material lives on other branches:

- [`main`](https://github.com/arfi-gl/brightwater-fde-reference/tree/main): the Full Stack demo app with tests,
  plus the complete PM Langflow kit (importable flows, learner starters, self-checks, Supabase schema, hosting guide).
- [`v0-full`](https://github.com/arfi-gl/brightwater-fde-reference/tree/v0-full): the Full Stack course build
  learners actually work in (Postgres, FastAPI, MCP, LangGraph, Claude Agent SDK, weekly starters).
