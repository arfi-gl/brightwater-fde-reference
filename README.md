# Brightwater: FDE Full Stack running project (prototype v0)

A small Streamlit app that shows the whole running project for the JHU x Great Learning FDE Full Stack track.
Brightwater Children's Trust is a **fictional** children's home in Eswatini. All donors, gifts and children are synthetic.

It is deliberately light: one app, one SQLite file, three Python packages. The heavier course version (Postgres,
FastAPI, MCP servers, LangGraph, Claude Agent SDK, Langfuse, Docker) is kept on the `v0-full` branch.

The PM track's version (Langflow flows on the same data) is in [`pm-kit/`](pm-kit/README.md).

## What is in it

| Page | Course weeks | What it shows |
|---|---|---|
| Home | | The story, the data, offline/live status, a reset button |
| 1 · Vendor app | Week 1 | The vendor's FollowUp Assistant, with 8 planted defects to diagnose |
| 2 · Follow-ups review | Weeks 2-3 | The rebuilt workflow: rules pick donors, Claude drafts, code checks, a person approves |
| 3 · Value and adoption | Weeks 3-4 | Cost per letter, monthly projection, and who is really using it |
| 4 · Board view | Week 6 | Board tables and a 30/60/90-day forecast; Claude only writes the summary |
| 5 · Next best action | Week 8 | A read-only agent that chooses its own tool calls, plus a 10-case eval gate |
| 6 · Child updates | Week 9 | A volunteer's unsafe pipeline, and the fixed one with consent, redaction and review |

## How the code is laid out

```
Home.py, pages/       the Streamlit screens (no business logic)
core/data.py          builds the synthetic data, with the planted problems
core/db.py            SQLite helpers; creates and seeds brightwater.db on first run
core/llm.py           the only place that calls Claude; logs tokens and cost; offline stand-in
core/followup.py      Week 1 vendor code (buggy) and the Weeks 2-3 workflow
core/value.py         Weeks 3-4 cost and adoption numbers
core/board.py         Week 6 board view and forecast
core/nba.py           Week 8 agent loop, tools and evals
core/child_updates.py Week 9 volunteer version and fixed pipeline
tests/                7 fast tests (run offline)
instructor/           answer keys: move to a private repo before learners see this
```

## Run it on your laptop

You need Python 3.11 or newer.

```bash
git clone https://github.com/arfi-gl/brightwater-fde-reference.git
cd brightwater-fde-reference
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run Home.py
```

Your browser opens at http://localhost:8501. With no API key, the app runs in **offline mode**: everything works,
and Claude's text is replaced by a clearly labelled stand-in. Nothing costs money.

**To use real Claude**, get an API key from the Claude Console (console.anthropic.com), then either:

- set it in your terminal before starting the app: `export ANTHROPIC_API_KEY=...` (Windows: `set ANTHROPIC_API_KEY=...`), or
- copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and put the key there. That file is git-ignored.

The default model is `claude-haiku-5-5` (the agent on page 5 uses `claude-sonnet-5-5`). The app stops calling
Claude once it has spent $2; change that with `SPEND_CAP_USD`.

The **Reset** button on the home page puts all data back to the starting point. You can also delete `brightwater.db`.

## Deploy it (Streamlit Community Cloud, free)

1. Sign in at share.streamlit.io with GitHub and allow it to see `arfi-gl/brightwater-fde-reference`.
2. Click **Create app**, pick the repo, branch `main`, main file `Home.py`, and **Deploy**.
3. Optional, for live Claude: in the app's **Settings > Secrets**, paste `ANTHROPIC_API_KEY = "..."` and save.
4. Share the URL. Note that the demo database resets whenever the app restarts, which is fine for a prototype.

## Tests

```bash
python -m pytest -q
```

GitHub Actions runs the same tests on every push (`.github/workflows/ci.yml`).
