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

## Full Stack track: learners write the code

| Week | What learners do | Demo page |
|---|---|---|
| 1 | Deploy the vendor's FollowUp Assistant and diagnose its 8 planted defects | 1 · Vendor app |
| 2-3 | Rebuild it as a workflow: rules pick the donors, Claude drafts, code checks, a person approves | 2 · Follow-ups review |
| 3-4 | Prove the value: cost per letter, monthly projection, who is really using it | 3 · Value and adoption |
| 6 | Board view: income against budget and last year, a 30/60/90-day forecast; Claude only writes the summary | 4 · Board view |
| 8 | A read-only agent that picks its own tools to suggest each donor's next best action, gated by evals | 5 · Next best action |
| 9 | Fix a volunteer's unsafe child-update pipeline: consent, redaction and staff review | 6 · Child updates |

## PM track: learners shape, test and govern, without code

PM learners work in Langflow, a visual flow builder, with Claude as their helper.

| Week | What learners do |
|---|---|
| 1 | Use the vendor's flow and write the defect list ([screenshot](docs/pm/pm_w1_canvas.png)) |
| 2 | Rebuild it as fixed steps with a check step and a person who sends, then deploy it as a chat page ([screenshot](docs/pm/pm_w2_canvas.png)) |
| 3-4 | Value case, user acceptance testing and adoption, from the Week 2 flow's usage and cost logs |
| 5 | Build a small agent with two tools that can draft but never approve ([screenshot](docs/pm/pm_w5_canvas.png)), and run a readiness review of the vendor's child-update pipeline |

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

## The full builds

This branch is deliberately small. The full material lives on other branches:

- [`main`](https://github.com/arfi-gl/brightwater-fde-reference/tree/main): this demo app with tests, plus the
  complete PM Langflow kit (all flows, learner starters, self-checks, Supabase schema, hosting guide).
- [`v0-full`](https://github.com/arfi-gl/brightwater-fde-reference/tree/v0-full): the Full Stack course build
  learners actually work in (Postgres, FastAPI, MCP, LangGraph, Claude Agent SDK, weekly starters).
