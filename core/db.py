"""SQLite storage. One file, no server to install.

The database is created and filled on first use. Delete the file (or press "Reset data" on
the home page) to start again from the same seeded data.
"""
import json
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path

DB_PATH = Path(os.getenv("BW_DB", Path(__file__).resolve().parent.parent / "brightwater.db"))

SCHEMA = """
create table staff (id text primary key, name text, role text, active int, left_on text);
create table donors (id text primary key, first_name text, last_name text, org_name text, donor_type text,
  email text, city text, state text, country text, portfolio_owner text, do_not_contact int, email_opt_out int,
  is_sponsor int, first_gift_date text, created_at text);
create table portfolio_assignments (donor_id text, staff_id text, start_date text, end_date text);
create table recurring_plans (id text primary key, donor_id text, amount real, frequency text, status text,
  started_on text, last_failed_on text);
create table gifts (id text primary key, donor_id text, amount real, gift_date text, fund text, channel text,
  status text, recurring_plan_id text, is_capital int, daf_advisor_id text, receipt_sent int,
  thank_you_sent_on text, notes text);
create table soft_credits (id text primary key, gift_id text, donor_id text, amount real, reason text);
create table contacts (id text primary key, donor_id text, staff_id text, contact_date text, contact_type text,
  campaign text, notes text);
create table tasks (id text primary key, donor_id text, staff_id text, due_date text, status text, description text);
create table planned_asks (id text primary key, donor_id text, staff_id text, amount real, expected_date text,
  stage text, probability real);
create table budget (month text, line text, amount real);
create table actuals (month text, line text, amount real);
create table cash_forecast (month text, opening real, receipts real, disbursements real, closing real);
create table children (id text primary key, first_name text, last_name text, age int, house text,
  photo_consent int, sponsor_donor_id text);
create table caregiver_notes (id text primary key, child_id text, note_date text, author text, note text,
  photo_path text);

-- written by the app
create table llm_calls (id integer primary key, ts text default current_timestamp, component text, model text,
  mode text, input_tokens int, output_tokens int, latency_ms int, cost_usd real);
create table drafts (id integer primary key, run_id text, donor_id text, staff_id text, reason_code text,
  reason text, facts text, subject text, body text, problems text, status text default 'pending',
  reviewer text, reviewed_at text, feedback text, rating int, created_at text default current_timestamp);
create table app_events (id integer primary key, ts text default current_timestamp, user_name text, event text);
create table outbox (id integer primary key, ts text default current_timestamp, to_donor_id text, subject text,
  body text, attachments text, source text);
create table child_update_queue (id integer primary key, child_id text, sponsor_donor_id text, draft text,
  redactions text, photo_allowed int, problems text, status text default 'pending', reviewer text,
  created_at text default current_timestamp);
create table audit_log (id integer primary key, ts text default current_timestamp, actor text, action text,
  entity_id text, detail text);
"""

TABLES = ["staff", "donors", "portfolio_assignments", "recurring_plans", "gifts", "soft_credits", "contacts",
          "tasks", "planned_asks", "budget", "actuals", "cash_forecast", "children", "caregiver_notes"]
DATE_COLS = {"left_on", "first_gift_date", "created_at", "start_date", "end_date", "started_on", "last_failed_on",
             "gift_date", "thank_you_sent_on", "contact_date", "due_date", "expected_date", "month", "note_date"}


def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def _out(v):
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=str)
    return v


def _parse(row: sqlite3.Row) -> dict:
    d = dict(row)
    for k, v in d.items():
        if k in DATE_COLS and isinstance(v, str) and len(v) == 10:
            d[k] = date.fromisoformat(v)
    return d


def rows(sql: str, params=()) -> list[dict]:
    ensure_seeded()
    with _conn() as c:
        return [_parse(r) for r in c.execute(sql, [_out(p) for p in params])]


def one(sql: str, params=()) -> dict | None:
    r = rows(sql, params)
    return r[0] if r else None


def run(sql: str, params=()) -> int:
    ensure_seeded()
    with _conn() as c:
        cur = c.execute(sql, [_out(p) for p in params])
        return cur.lastrowid


def reset():
    """Drop everything and reload the seeded data."""
    from core import data as G
    DB_PATH.unlink(missing_ok=True)
    built = G.build()
    with _conn() as c:
        c.executescript(SCHEMA)
        for t in TABLES:
            items = built[t]
            cols = list(items[0].keys())
            c.executemany(f"insert into {t} ({','.join(cols)}) values ({','.join('?' * len(cols))})",
                          [[_out(r[k]) for k in cols] for r in items])


def ensure_seeded():
    if not DB_PATH.exists():
        reset()
