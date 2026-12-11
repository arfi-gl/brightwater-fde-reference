"""Mock "DonorBase" CRM and "Ledger" finance API over the Brightwater database.

This is the client's system of record as learners see it. Read endpoints mirror what a
real nonprofit CRM exposes; a couple of writes (log a contact, complete a task) let the
workflow close the loop.

Fault injection (for scheduled "incidents"): set MOCK_FAULTS to a comma list of
  slow        add 2-4s latency to every call
  flaky       ~15% of calls return 503
  stale_owner portfolio_owner is served from the stale CRM field (already the default)
Run:  uvicorn mock_api.app:app --port 8001
"""
import os
import random
import time
from datetime import date

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

from bw import db

app = FastAPI(title="Brightwater DonorBase + Ledger (mock)")
API_KEY = os.getenv("MOCK_API_KEY", "dev-key")
FAULTS = set(filter(None, os.getenv("MOCK_FAULTS", "").split(",")))


def guard(x_api_key: str = Header(default="")):
    if x_api_key != API_KEY:
        raise HTTPException(401, "bad api key")
    if "slow" in FAULTS:
        time.sleep(random.uniform(2, 4))
    if "flaky" in FAULTS and random.random() < 0.15:
        raise HTTPException(503, "upstream unavailable")


@app.get("/health")
def health():
    return {"ok": True, "faults": sorted(FAULTS)}


# ---------------- CRM ----------------
@app.get("/crm/donors", dependencies=[Depends(guard)])
def donors(owner: str | None = None, limit: int = 500):
    sql = "select * from donors"
    params = []
    if owner:
        sql += " where portfolio_owner = %s"
        params.append(owner)
    return db.query(sql + " order by id limit %s", params + [limit])


@app.get("/crm/donors/{donor_id}", dependencies=[Depends(guard)])
def donor(donor_id: str):
    row = db.one("select * from donors where id=%s", (donor_id,))
    if not row:
        raise HTTPException(404)
    return row


@app.get("/crm/donors/{donor_id}/gifts", dependencies=[Depends(guard)])
def donor_gifts(donor_id: str):
    return db.query("select * from gifts where donor_id=%s order by gift_date desc", (donor_id,))


@app.get("/crm/donors/{donor_id}/soft-credits", dependencies=[Depends(guard)])
def donor_soft(donor_id: str):
    return db.query("select s.*, g.gift_date from soft_credits s join gifts g on g.id=s.gift_id "
                    "where s.donor_id=%s", (donor_id,))


@app.get("/crm/donors/{donor_id}/contacts", dependencies=[Depends(guard)])
def donor_contacts(donor_id: str):
    return db.query("select * from contacts where donor_id=%s order by contact_date desc", (donor_id,))


@app.get("/crm/staff", dependencies=[Depends(guard)])
def staff():
    return db.query("select * from staff order by id")


@app.get("/crm/tasks", dependencies=[Depends(guard)])
def tasks(staff_id: str | None = None, status: str = "open"):
    if staff_id:
        return db.query("select * from tasks where staff_id=%s and status=%s", (staff_id, status))
    return db.query("select * from tasks where status=%s", (status,))


@app.get("/crm/planned-asks", dependencies=[Depends(guard)])
def planned_asks():
    return db.query("select * from planned_asks order by expected_date")


@app.get("/crm/recurring-plans", dependencies=[Depends(guard)])
def recurring(status: str | None = None):
    if status:
        return db.query("select * from recurring_plans where status=%s", (status,))
    return db.query("select * from recurring_plans")


class ContactIn(BaseModel):
    donor_id: str
    staff_id: str
    contact_type: str
    notes: str = ""


@app.post("/crm/contacts", dependencies=[Depends(guard)])
def log_contact(c: ContactIn):
    cid = f"c{int(time.time() * 1000)}"
    db.execute("insert into contacts (id, donor_id, staff_id, contact_date, contact_type, notes) "
               "values (%s,%s,%s,%s,%s,%s)", (cid, c.donor_id, c.staff_id, date.today(), c.contact_type, c.notes))
    return {"id": cid}


# ---------------- Ledger ----------------
@app.get("/ledger/actuals", dependencies=[Depends(guard)])
def actuals(year: int | None = None):
    if year:
        return db.query("select * from actuals where extract(year from month)=%s order by month, line", (year,))
    return db.query("select * from actuals order by month, line")


@app.get("/ledger/budget", dependencies=[Depends(guard)])
def budget(year: int = 2026):
    return db.query("select * from budget where extract(year from month)=%s order by month, line", (year,))


@app.get("/ledger/cash-forecast", dependencies=[Depends(guard)])
def cash_forecast():
    return db.query("select * from cash_forecast order by month")
