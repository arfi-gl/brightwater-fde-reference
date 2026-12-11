# Brightwater Children's Trust: FDE Full Stack reference build (v0)

The running project for the JHU x Great Learning **FDE Full Stack** track, built end to end so the curriculum can be worked backwards from it. Brightwater is a fictional children's home in Eswatini. Every donor, gift, child, note and photo in this repo is synthetic.

**The story.** A vendor built Brightwater a "FollowUp Assistant" that half works. Learners inherit it, deploy it, find what is wrong (Week 1), replace it with a deterministic workflow staff trust (Weeks 2-4), build a board view and forecast agent over a finance MCP server a contractor left broken (Week 6), ship it safely (Week 7), build and evaluate a small autonomous agent (Week 8), and fix a volunteer's unsafe child-update pipeline (Week 9).

> v0 status: everything below runs end to end locally and in CI. Claude calls run **live** when `ANTHROPIC_API_KEY` is set and fall back to **offline mode** otherwise: deterministic stand-in text, labelled `[OFFLINE STAND-IN]` and logged with `mode='offline'`, so nothing is mistaken for model output. Deployment config is included but has not been deployed yet.

## Week by week

| Week | Learners | In this repo | Deploys to |
|---|---|---|---|
| 1 | Fork, deploy the vendor app unchanged, use it, profile the data, log defects | `week01_vendor_followup/` (deliberately buggy), answer key `instructor/week01_defects.md` | Render (`bw-vendor-followup`) |
| 2 | Fix the defects; rebuild as select → draft (Claude, schema) → validate → review queue | `week02_workflow/` (`selection.py`, `drafting.py`, `pipeline.py`, `api.py`, `review_app.py`) | Render (`bw-api`) + Streamlit Cloud |
| 3 | Cost model from real token logs; UAT with simulated staff; in-app feedback (v1.1) | `week03_04_value_adoption/cost_model.py`, `traffic_sim.py`; ratings in the review screen | same |
| 4 | Adoption metrics, report, handoff | `week03_04_value_adoption/dashboard.py` | Streamlit Cloud |
| 6 | Fix the contractor's MCP server; build the board view + 30/60/90 forecast agent (LangGraph + MCP) | `week06_board_agent/contractor_mcp_server.py` (broken), `finance_mcp_server.py` (fixed), `board_agent.py`; key `instructor/week06_mcp_defects.md` | Render (`bw-finance-mcp`, `/board-view` on `bw-api`) |
| 7 | Tests, red-team, Docker, CI/CD with tests as a gate, rollback | `tests/`, `week07_ship/`, `Dockerfile`, `.github/workflows/ci.yml`, `render.yaml` | GitHub Actions → Render |
| 8 | Read-only next-best-action agent (Claude Agent SDK), tracing, evals, release gate | `week08_nba_agent/agent.py`, `evals.py`, `bw/tracing.py` (Langfuse + local JSONL) | `/next-best-actions` on `bw-api` |
| 9 | Fix the volunteer's child-update pipeline: consent gate, redaction, human review, audit | `week09_child_updates/volunteer_pipeline.py` (unsafe), `pipeline.py`, `review_app.py`; key `instructor/week09_child_update_defects.md` | Streamlit Cloud |

Shared pieces: `data/` (schema, seeded generator, loader), `mock_api/` (the client's "DonorBase" CRM and "Ledger" API, with fault injection), `bw/` (config, DB, the single Claude wrapper that logs every call, tracing), `service.py` (the one API service).

## The data

`python -m data.seed` builds ~420 donors, ~5,300 gifts, contacts, tasks, pipeline, budget, actuals, the finance team's cash forecast, 30 children and 60 caregiver notes. It is seeded, so every learner gets the same data. The story numbers are checked by `tests/test_data_calibration.py`:

- individuals give 93% of revenue; the top fifth of donors give 88%
- Jan-Nov receipts are up 18.6% on last year
- Ben Adeyemi's portfolio is down 28%, about 5% excluding a one-off 2025 capital gift

Planted problems (answer key in `instructor/planted_problems.json` after seeding): 6 duplicate donors, 3 DAF grants double-counted as personal checks, the Nov 2026 appeal imported as `touchpoint`, 9 failing sponsorships, 14 unthanked gifts, 5 do-not-contact donors (2 major), a departed staff member still owning donors and tasks, a non-repeating capital gift, 6 children without photo consent, and 15 caregiver notes with sensitive details.

## Run it locally (10 minutes)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # optional: add ANTHROPIC_API_KEY for live Claude calls
export $(grep -v '^#' .env | xargs) # or set DATABASE_URL yourself (local Postgres or Supabase)
python -m data.seed               # creates tables and loads the synthetic data
pytest -q                         # 32 tests, offline, needs Postgres
```

## Demo script (about 15 minutes)

1. **Week 1, the inherited mess.** `uvicorn week01_vendor_followup.app:app --port 8010`, open http://localhost:8010. Point out Karen Ridley and Brian Maddox (do-not-contact), "Pat Hale" and "Joe Gentry" (duplicates of existing donors), lifetime totals inflated by failed gifts, and letters that invent a child.
2. **Weeks 2-3, the workflow.** `uvicorn service:app --port 8000` and `streamlit run week02_workflow/review_app.py`. Pick Carla Mendes, generate this week's list, and open a draft: it shows the reason, merged duplicates and stale-owner flags. Approve one, edit one, reject one with feedback.
3. **Week 3, UAT and value.** `python -m week03_04_value_adoption.traffic_sim --days 10 --max-drafts 30`, then `python -m week03_04_value_adoption.cost_model`.
4. **Week 4, adoption.** `streamlit run week03_04_value_adoption/dashboard.py`: Grace Liu's usage drops off, and Ben rejects a third of drafts as "too formal". That's the adoption story.
5. **Week 6, board view.** `python -m week06_board_agent.board_agent` (or `GET /board-view`). It shows +18.6% overall, Ben's -28% explained by the capital gift, the capital budget that never arrived, and the forecast against finance's spreadsheet. Then show `tests/test_mcp_servers.py`: the contractor server duplicates pledges on retry and can read child data, and the fixed one can't.
6. **Week 7, shipping.** Show a CI run, `render.yaml`, and the rollback drill in `week07_ship/README.md`.
7. **Week 8, autonomous agent.** `python -m week08_nba_agent.agent --staff s_ben` and `python -m week08_nba_agent.evals --gate`. With a live key, this is where the agent visibly struggles with raw CRM data, and the evals catch it. Traces are in `traces/`, and in Langfuse if its keys are set.
8. **Week 9, safeguarding.** Run `python -m week09_child_updates.volunteer_pipeline` and show an outbox row with a hospital visit and a surname. Then run `streamlit run week09_child_updates/review_app.py`, prepare updates, and show the redactions, the photo-consent handling, and the audit log.

## Deploying (when ready)

- **Database:** create a free Supabase project, then set `DATABASE_URL` to its session-pooler connection string and run `python -m data.seed` once.
- **APIs:** in Render, go to New > Blueprint and select this repo. Set `DATABASE_URL`, `ANTHROPIC_API_KEY` and `APP_TOKEN` on each service.
- **Streamlit apps:** deploy them on share.streamlit.io with secrets `API_URL`, `APP_TOKEN` and `DATABASE_URL` (the dashboard and the Week 9 review read the database directly).
- **Langfuse:** create a free Cloud project and set `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` on `bw-api`.
- **CI/CD:** see `week07_ship/README.md`.

## Known gaps in v0

- Claude-written outputs have only been run in offline mode so far. Prompts, schema and code paths are in place; a live run is the next step, along with tuning the drafting prompt against `week07_ship/promptfooconfig.yaml`.
- No deployment has been tested yet. The Docker image builds in CI but has not been built locally. When the MCP server is deployed over HTTP, it may need host settings for its DNS-rebinding protection.
- Auth is a shared token (`APP_TOKEN`), and the dashboards read the database directly. That's fine for a course, but Week 9 should call it out.
- Week 10 capstone kit (claims agent, new domain) is not built yet.
