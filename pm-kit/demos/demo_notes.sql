-- PM Week 5 demos D1-D2: the approval pattern on a demo table (not the follow-up tracker).
-- Run in the Supabase SQL editor. The demo agent gets two SQL tools using the demo_reader login:
-- one reads demo_notes, one inserts a note. Then ask the agent to approve a note and show it fail.
create schema if not exists demo;

create table if not exists demo.demo_notes (
  id bigint generated always as identity primary key,
  topic text not null,
  note text not null,
  status text not null default 'pending' check (status in ('pending', 'approved', 'rejected')),
  created_at timestamptz not null default now()
);

do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'demo_reader') then
    create role demo_reader login password 'CHANGE-ME-in-supabase';
  end if;
end $$;

grant usage on schema demo to demo_reader;
grant select on demo.demo_notes to demo_reader;
grant insert (topic, note) on demo.demo_notes to demo_reader;   -- status stays 'pending': no update, no delete
alter role demo_reader set search_path = demo;
alter role demo_reader set statement_timeout = '10s';

-- What the demo shows the agent trying, and the database refusing:
--   update demo.demo_notes set status = 'approved' where id = 1;   -- ERROR: permission denied
