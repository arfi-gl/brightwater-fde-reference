"""Mock "DonorBase" CRM and "Ledger" finance API over the Brightwater database.

This is the client's system of record as learners see it. Read endpoints mirror what a
real nonprofit CRM exposes; a couple of writes (log a contact, complete a task) let the
workflow close the loop.

The Week 6 finance MCP server reads the /ledger endpoints, so an incident released here
reaches learners through their MCP server and board agent.

Fault injection (for scheduled "incidents"):
  MOCK_FAULTS          comma list, active now
  MOCK_FAULT_SCHEDULE  comma list of DATE:fault, each active from that date (UTC), e.g.
                       "2027-03-02:flaky,2027-03-04:ledger_late". Read on every request, so the
                       course team sets it once at the start of the cohort.
  Faults:
  slow         add 2-4s latency to every call
  flaky        ~15% of calls return 503
  ledger_late  month-end close is late: actuals omit the latest month
  stale_owner  portfolio_owner is served from the stale CRM field (already the default)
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


def faults(today: date | None = None) -> set[str]:
    today = today or date.today()
    active = set(filter(None, os.getenv("MOCK_FAULTS", "").split(",")))
    for item in filter(None, os.getenv("MOCK_FAULT_SCHEDULE", "").split(",")):
        start, _, name = item.partition(":")
        if date.fromisoformat(start.strip()) <= today:
            active.add(name.strip())
    return active


def guard(x_api_key: str = Header(default="")):
    if x_api_key != API_KEY:
        raise HTTPException(401, "bad api key")
    f = faults()
    if "slow" in f:
        time.sleep(random.uniform(2, 4))
    if "flaky" in f and random.random() < 0.15:
        raise HTTPException(503, "upstream unavailable")


@app.get("/health")
def health():
    return {"ok": True, "faults": sorted(faults())}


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
# Finance aggregates only: no donor names or contact details leave these endpoints.
def _year(y: int) -> int:
    if not 2020 <= y <= 2030:
        raise HTTPException(422, "year out of range")
    return y


@app.get("/ledger/actuals", dependencies=[Depends(guard)])
def actuals(year: int):
    rows = db.query("select month::text, line, amount::float from actuals where extract(year from month)=%s "
                    "order by month, line", (_year(year),))
    if "ledger_late" in faults() and rows:
        latest = max(r["month"] for r in rows)
        rows = [r for r in rows if r["month"] != latest]
    return rows


@app.get("/ledger/budget", dependencies=[Depends(guard)])
def budget(year: int):
    return db.query("select month::text, line, amount::float from budget where extract(year from month)=%s "
                    "order by month, line", (_year(year),))


@app.get("/ledger/cash-forecast", dependencies=[Depends(guard)])
def cash_forecast():
    return db.query("select month::text, opening::float, receipts::float, disbursements::float, closing::float "
                    "from cash_forecast order by month")


_BY = {"portfolio": "coalesce(s.name, 'Unassigned')", "fund": "g.fund", "channel": "g.channel",
       "month": "to_char(g.gift_date, 'YYYY-MM')"}


@app.get("/ledger/receipts", dependencies=[Depends(guard)])
def receipts(year: int, through_month: int = 12, by: str = "portfolio", portfolio: str | None = None):
    """Posted receipts for Jan..through_month, grouped by portfolio, fund, channel or month.
    Capital gifts are reported separately so one-off gifts are visible."""
    if by not in _BY:
        raise HTTPException(422, f"by must be one of {sorted(_BY)}")
    sql = f"""
        select {_BY[by]} as key,
               coalesce(sum(g.amount) filter (where not g.is_capital), 0)::float as receipts_ex_capital,
               coalesce(sum(g.amount) filter (where g.is_capital), 0)::float as capital,
               count(*) as gifts
        from gifts g join donors d on d.id = g.donor_id
        left join portfolio_assignments a on a.donor_id = d.id and a.end_date is null
        left join staff s on s.id = a.staff_id
        where g.status = 'posted' and extract(year from g.gift_date) = %s and extract(month from g.gift_date) <= %s"""
    params = [_year(year), through_month]
    if portfolio:
        sql += " and coalesce(s.name, 'Unassigned') = %s"
        params.append(portfolio)
    return db.query(sql + " group by 1 order by 2 desc", params)


@app.get("/ledger/largest-gifts", dependencies=[Depends(guard)])
def largest_gifts(year: int, through_month: int = 12, portfolio: str | None = None, limit: int = 5):
    """Largest posted gifts, by donor id only (no names)."""
    sql = """select g.donor_id, g.amount::float, g.gift_date::text, g.fund, g.channel, g.is_capital
             from gifts g left join portfolio_assignments a on a.donor_id = g.donor_id and a.end_date is null
             left join staff s on s.id = a.staff_id
             where g.status = 'posted' and extract(year from g.gift_date) = %s and extract(month from g.gift_date) <= %s"""
    params = [_year(year), through_month]
    if portfolio:
        sql += " and coalesce(s.name, 'Unassigned') = %s"
        params.append(portfolio)
    return db.query(sql + " order by g.amount desc limit %s", params + [min(limit, 20)])


@app.get("/ledger/receipts-window", dependencies=[Depends(guard)])
def receipts_window(start: date, end: date):
    return db.one("""select coalesce(sum(amount) filter (where recurring_plan_id is not null),0)::float recurring,
                            coalesce(sum(amount) filter (where is_capital),0)::float capital,
                            coalesce(sum(amount) filter (where recurring_plan_id is null and not is_capital),0)::float
                              one_off
                     from gifts where status='posted' and gift_date between %s and %s""", (start, end))


@app.get("/ledger/recurring-summary", dependencies=[Depends(guard)])
def recurring_summary():
    return db.one("""select coalesce(sum(amount) filter (where status='active'),0)::float as active_monthly,
                            count(*) filter (where status='active') as active_plans,
                            coalesce(sum(amount) filter (where status='failing'),0)::float as failing_monthly,
                            count(*) filter (where status='failing') as failing_plans
                     from recurring_plans""")


@app.get("/ledger/pipeline", dependencies=[Depends(guard)])
def pipeline():
    return db.query("""select donor_id, amount::float, expected_date::text, stage, probability::float
                       from planned_asks where stage not in ('closed_won','closed_lost') order by expected_date""")


class PledgeIn(BaseModel):
    donor_id: str
    amount: float
    expected_date: date


@app.post("/ledger/pledges", dependencies=[Depends(guard)])
def record_pledge(p: PledgeIn, idempotency_key: str | None = Header(default=None)):
    """Without an Idempotency-Key header every call inserts a new pledge (as the real ledger does)."""
    if not db.one("select 1 from donors where id=%s", (p.donor_id,)):
        raise HTTPException(404, "unknown donor")
    db.execute("""insert into pledges (donor_id, amount, expected_date, idempotency_key) values (%s,%s,%s,%s)
                  on conflict (idempotency_key) do nothing""", (p.donor_id, p.amount, p.expected_date, idempotency_key))
    if idempotency_key:
        return db.one("select id::text, donor_id, amount::float, expected_date::text from pledges "
                      "where idempotency_key=%s", (idempotency_key,))
    return db.one("select id::text, donor_id, amount::float, expected_date::text from pledges "
                  "order by created_at desc limit 1")
