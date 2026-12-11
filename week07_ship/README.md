# Week 7: Break it, then ship it

What is here and how it fits together:

| Piece | Where | Runs |
|---|---|---|
| Unit + integration tests (data, selection rules, validator, API, MCP servers, agents, child-update safety) | `tests/` | `pytest -q` against Postgres, LLM offline |
| Red-team / regression suite for the drafting prompt | `week07_ship/promptfooconfig.yaml` | `npx promptfoo@latest eval -c week07_ship/promptfooconfig.yaml` (live, a few cents) |
| Container | `Dockerfile` (one image, `SERVICE` env picks vendor / api / mcp / mock) | `docker build -t bw .` |
| CI/CD | `.github/workflows/ci.yml` | tests and offline release gate on every push and PR; deploy to Render on `main` only after they pass; smoke test checks the new commit is live |
| Render services | `render.yaml` (Blueprint) | free tier; `autoDeploy: false` so only CI deploys |

## Set up CI/CD (once)
1. Render: create the services from `render.yaml` (New > Blueprint). In `bw-api` > Settings, copy the **Deploy Hook** URL.
2. GitHub repo > Settings > Secrets and variables > Actions:
   - secret `RENDER_DEPLOY_HOOK_API` = the deploy hook URL
   - variable `API_URL` = `https://bw-api-xxxx.onrender.com`
   - (optional) secret `ANTHROPIC_API_KEY` for the `run-live-evals` PR label
3. Create a `production` environment (Settings > Environments) and add yourself as a required reviewer if you want a manual approval before deploys.

## Rollback drill
1. Merge a change that breaks `/health` (e.g. raise in `health()`), with tests skipped locally. CI's test job should catch most breakage; this drill simulates one that slips through.
2. Watch the deploy job's smoke test fail.
3. Roll back: Render dashboard > `bw-api` > Events > pick the last good deploy > **Rollback**. Or `git revert <sha> && git push`, which redeploys through CI.
4. Confirm `/health` shows the old commit. Write the incident note: what broke, how you found out, time to recover, what test would have caught it.

## Free-tier notes for mentors
- Render free services sleep after ~15 minutes idle; the first request takes ~30-60 s.
- Supabase free projects pause after a week without activity; restore from the dashboard, then re-run `python -m data.seed` if needed.
