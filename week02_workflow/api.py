"""Follow-up workflow API (deploys to Render). The Streamlit review screen calls this.

Run:  uvicorn week02_workflow.api:app --port 8000
"""
import os

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from bw import config, db
from week02_workflow import pipeline

app = FastAPI(title="Brightwater follow-up workflow", version="1.1")
APP_TOKEN = os.getenv("APP_TOKEN", "dev-token")


def auth(token: str):
    if token != APP_TOKEN:
        raise HTTPException(401, "bad token")


class RunIn(BaseModel):
    staff_id: str | None = None
    limit: int = 10
    requested_by: str = "system"


class ReviewIn(BaseModel):
    action: str
    reviewer: str
    subject: str | None = None
    body: str | None = None
    feedback: str | None = None
    rating: int | None = None


@app.get("/health")
def health():
    return {"ok": True, "llm_mode": config.LLM_MODE, "model": config.CLAUDE_MODEL,
            "version": os.getenv("RENDER_GIT_COMMIT", "local")[:7]}


@app.get("/staff")
def staff(x_token: str = Header(default="")):
    auth(x_token)
    return db.query("select id, name, role from staff where active and id <> 's_nomsa' order by name")


@app.post("/runs")
def create_run(body: RunIn, x_token: str = Header(default="")):
    auth(x_token)
    return pipeline.run(body.staff_id, min(body.limit, 25), body.requested_by)


@app.get("/queue")
def queue(staff_id: str | None = None, status: str = "pending", x_token: str = Header(default="")):
    auth(x_token)
    sql = """select dr.*, d.first_name || ' ' || d.last_name as donor_name from drafts dr
             join donors d on d.id = dr.donor_id where dr.status = %s"""
    params = [status]
    if staff_id:
        sql += " and dr.staff_id = %s"
        params.append(staff_id)
    return db.query(sql + " order by dr.created_at", params)


@app.post("/drafts/{draft_id}/review")
def review(draft_id: str, body: ReviewIn, x_token: str = Header(default="")):
    auth(x_token)
    try:
        return pipeline.review(draft_id, body.action, body.reviewer, body.subject, body.body, body.feedback,
                               body.rating)
    except KeyError:
        raise HTTPException(404)
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/events")
def event(body: dict, x_token: str = Header(default="")):
    """Front-end adoption events (screen views, edits started, etc.)."""
    auth(x_token)
    pipeline.log_event(body.get("user", "anon"), body.get("event", "unknown"), **body.get("detail", {}))
    return {"ok": True}


@app.get("/metrics")
def metrics(x_token: str = Header(default="")):
    auth(x_token)
    drafts = db.query("select status, count(*) n from drafts group by 1")
    cost = db.one("""select count(*) calls, coalesce(sum(input_tokens),0) tin, coalesce(sum(output_tokens),0) tout,
                     coalesce(sum(cost_usd),0) usd from llm_calls where component like 'workflow%%'""")
    return {"drafts": {r["status"]: r["n"] for r in drafts}, "llm": cost}
