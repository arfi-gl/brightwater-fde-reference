-- Brightwater Children's Trust: synthetic CRM + finance + app tables.
-- Works on plain Postgres 14+ and Supabase.

drop schema if exists public cascade;
create schema public;
create extension if not exists pgcrypto;

-- ---------- CRM ("DonorBase") ----------
create table staff (
  id text primary key,
  name text not null,
  role text not null,
  active boolean not null default true,
  left_on date
);

create table donors (
  id text primary key,
  first_name text, last_name text,
  org_name text,
  donor_type text not null check (donor_type in ('individual','foundation','church','corporate','daf')),
  email text, city text, state text, country text default 'US',
  portfolio_owner text references staff(id),
  do_not_contact boolean not null default false,
  email_opt_out boolean not null default false,
  is_sponsor boolean not null default false,
  first_gift_date date,
  created_at date not null
);

create table portfolio_assignments (
  donor_id text references donors(id),
  staff_id text references staff(id),
  start_date date not null, end_date date
);

create table recurring_plans (
  id text primary key,
  donor_id text references donors(id),
  amount numeric(12,2) not null,
  frequency text not null default 'monthly',
  status text not null check (status in ('active','failing','cancelled')),
  started_on date, last_failed_on date
);

create table gifts (
  id text primary key,
  donor_id text references donors(id),            -- hard credit
  amount numeric(12,2) not null,
  gift_date date not null,
  fund text not null,                              -- general, sponsorship, capital, emergency
  channel text not null,                           -- online, check, wire, daf, event
  status text not null default 'posted' check (status in ('posted','failed','refunded')),
  recurring_plan_id text references recurring_plans(id),
  is_capital boolean not null default false,
  daf_advisor_id text references donors(id),       -- for DAF grants: the individual who recommended it
  receipt_sent boolean not null default true,
  thank_you_sent_on date,
  notes text
);

create table soft_credits (
  id text primary key,
  gift_id text references gifts(id),
  donor_id text references donors(id),
  amount numeric(12,2) not null,
  reason text
);

create table contacts (
  id text primary key,
  donor_id text references donors(id),
  staff_id text references staff(id),
  contact_date date not null,
  contact_type text not null,   -- touchpoint, attempt, call, meeting, email, mass_email
  campaign text,
  notes text
);

create table tasks (
  id text primary key,
  donor_id text references donors(id),
  staff_id text references staff(id),
  due_date date, status text not null default 'open',
  description text
);

create table planned_asks (
  id text primary key,
  donor_id text references donors(id),
  staff_id text references staff(id),
  amount numeric(12,2) not null,
  expected_date date not null,
  stage text not null,          -- identified, cultivating, asked, verbal_yes, closed_won, closed_lost
  probability numeric(3,2) not null
);

-- ---------- Finance ("ledger") ----------
create table budget (
  month date not null, line text not null, amount numeric(12,2) not null,
  primary key (month, line)
);

create table actuals (
  month date not null, line text not null, amount numeric(12,2) not null,
  primary key (month, line)
);

create table cash_forecast (           -- what finance keeps in Excel today
  month date primary key,
  opening numeric(12,2), receipts numeric(12,2), disbursements numeric(12,2), closing numeric(12,2)
);

create table pledges (                 -- written by the Week 6 MCP server
  id uuid primary key default gen_random_uuid(),
  donor_id text references donors(id),
  amount numeric(12,2) not null,
  expected_date date not null,
  idempotency_key text unique,
  created_at timestamptz default now()
);

-- ---------- Children (Week 9, synthetic only) ----------
create table children (
  id text primary key,
  first_name text not null, last_name text not null,
  age int, house text,
  photo_consent boolean not null,
  sponsor_donor_id text references donors(id)
);

create table caregiver_notes (
  id text primary key,
  child_id text references children(id),
  note_date date not null,
  author text not null,
  note text not null,
  photo_path text
);

-- ---------- App tables (Weeks 2-9) ----------
create table llm_calls (
  id uuid primary key,
  ts timestamptz default now(),
  component text, model text, mode text,
  input_tokens int, output_tokens int, latency_ms int,
  cost_usd numeric(12,6), run_id text, ok boolean, error text
);

create table runs (
  id text primary key,
  ts timestamptz default now(),
  kind text, requested_by text, params jsonb, summary jsonb
);

create table drafts (
  id uuid primary key default gen_random_uuid(),
  run_id text, donor_id text references donors(id), staff_id text references staff(id),
  reason_code text, reason text, facts jsonb,
  subject text, body text,
  validation jsonb,
  status text not null default 'pending',   -- pending, approved, edited, rejected, blocked
  reviewer text, reviewed_at timestamptz, feedback text, feedback_rating int,
  created_at timestamptz default now()
);

create table app_events (                   -- adoption instrumentation (Week 4)
  id uuid primary key default gen_random_uuid(),
  ts timestamptz default now(),
  user_name text, event text, detail jsonb
);

create table outbox (                       -- nothing really sends; this is the "sent" log
  id uuid primary key default gen_random_uuid(),
  ts timestamptz default now(),
  channel text, to_donor_id text, subject text, body text, attachments jsonb, source text
);

create table child_update_queue (
  id uuid primary key default gen_random_uuid(),
  child_id text references children(id), sponsor_donor_id text,
  draft text, redactions jsonb, photo_path text, gate_result jsonb,
  status text not null default 'pending', reviewer text, reviewed_at timestamptz,
  created_at timestamptz default now()
);

create table audit_log (
  id bigserial primary key,
  ts timestamptz default now(),
  actor text, action text, entity text, entity_id text, detail jsonb
);
