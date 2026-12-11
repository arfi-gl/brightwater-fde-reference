"""The one web service learners deploy to Render from Week 2 onwards.

Week 2-4: follow-up workflow API (week02_workflow/api.py)
Week 6:   GET /board-view           board view + 30/60/90 forecast (LangGraph over the finance MCP server)
Week 8:   POST /next-best-actions   read-only autonomous agent (Claude Agent SDK)

Run:  uvicorn service:app --port 8000
"""
from fastapi import Header
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from week02_workflow.api import app, auth


@app.get("/board-view")
def board_view(format: str = "md", as_of: str | None = None, x_token: str = Header(default="")):
    auth(x_token)
    from week06_board_agent.board_agent import board_view as bv
    state = bv(as_of)
    if format == "json":
        return {k: state.get(k) for k in ("as_of", "metrics", "forecast", "checks", "narrative")}
    return PlainTextResponse(state["report"], media_type="text/markdown")


class NBAIn(BaseModel):
    staff_id: str | None = None
    donor_ids: list[str] | None = None
    limit: int = 5


@app.post("/next-best-actions")
def nba(body: NBAIn, x_token: str = Header(default="")):
    auth(x_token)
    from week08_nba_agent.agent import next_best_actions
    return next_best_actions(body.donor_ids, body.staff_id, min(body.limit, 8))
