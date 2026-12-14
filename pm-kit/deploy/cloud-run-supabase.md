# Deploy Langflow for the PM track: Google Cloud Run + Supabase

Each PM learner runs their own Langflow 1.14 on Google Cloud Run, with its flows and the Brightwater data in one
free Supabase project. Learners follow these steps with Claude's help; they never write code.

Tested on 14 Dec 2026 with Langflow 1.14.0 against a local PostgreSQL 16 (flows saved, server restarted, flows
still there). Not yet tested on a real Cloud Run service or a real Supabase pooler: do that once with GL's own
accounts before the course.

## Why this setup

- Hugging Face Docker Spaces need a paid plan since mid-2026, and Spaces can only call out on ports 80, 443 and
  8080, so Langflow there cannot reach a Postgres database.
- Langflow uses about 1.7 GB of memory when idle, so 512 MB free tiers (Render, Koyeb) don't fit.
- Cloud Run's free tier (per billing account, per month: 180,000 vCPU-seconds, 360,000 GiB-seconds, 2 million
  requests) covers a learner's course use when the service scales to zero. Learners must add a card to a Google
  Cloud billing account. Tell them before enrolment, with a budget alert step below.
- Cloud Run's disk is wiped on every restart, so Langflow keeps its flows in Supabase.

## 1. Supabase (about 10 minutes)

1. Create a free Supabase project. Note the database password.
2. Open **SQL editor**, paste `pm-kit/supabase/brightwater_pm.sql`, run it. Then run
   `alter role flow_reader password '<a new password>';`
3. Open **Connect** and copy the **Session pooler** string (port 5432). The free plan's direct connection is
   IPv6 only, and Cloud Run needs IPv4. Do not use the transaction pooler (port 6543) for Langflow.
4. Make two connection strings from it:
   - `LANGFLOW_DATABASE_URL`: the pooler string as given, user `postgres.<project-ref>`. Langflow's own tables go
     in the `public` schema.
   - `BRIGHTWATER_DB_URL`: the same string with user `flow_reader.<project-ref>` and the flow_reader password.
     This login can read the donor data and add pending drafts. It cannot change donors, approve drafts, or read
     Langflow's own tables.

## 2. Cloud Run (about 15 minutes)

1. In Google Cloud, create a project, link a billing account, and set a **budget alert** at $5.
2. **Cloud Run → Deploy container → Service**.
   - Container image URL: `docker.io/langflowai/langflow:1.14.0` (pin the version; never `latest`).
   - Region: the one nearest the Supabase project.
   - Authentication: **Allow public access** (Langflow has its own login; see step 3).
   - Billing: **Request-based**. Minimum instances **0**, maximum **1**.
   - Container port **7860**. Memory **2 GiB**, CPU **1**. Request timeout 300 s.
3. Variables and secrets (put the starred ones in **Secret Manager**, never as plain variables):

   | Variable | Value |
   |---|---|
   | `LANGFLOW_DATABASE_URL` * | the Supabase session pooler string from step 1 |
   | `LANGFLOW_SECRET_KEY` * | a Fernet key. Ask Claude for the one-line command; a random word will not work |
   | `LANGFLOW_SUPERUSER` | the learner's admin user name |
   | `LANGFLOW_SUPERUSER_PASSWORD` * | a strong password |
   | `ANTHROPIC_API_KEY` * | the learner's Claude API key |
   | `LANGFLOW_AUTO_LOGIN` | `False` |
   | `LANGFLOW_ENABLE_SIGNUP` | `False` |
   | `LANGFLOW_VARIABLES_TO_GET_FROM_ENVIRONMENT` | `ANTHROPIC_API_KEY` |
   | `LANGFLOW_WORKERS` | `1` |
   | `LANGFLOW_DO_NOT_TRACK` | `true` |

4. Deploy. The first start takes about a minute while Langflow creates its tables in Supabase. Later, the first
   request after the service has been idle also waits about a minute.
5. Open the service URL and sign in.

## 3. Inside Langflow

1. **Settings → Global variables → Add**: name `BRIGHTWATER_DB_URL`, type **Generic**, value from step 1.
   It must be Generic: Langflow 1.14 refuses Credential variables in a database URL field. The trade-off is that
   the URL can show up in component output and logs, which is why it uses the low-privilege `flow_reader` login.
2. `ANTHROPIC_API_KEY` appears there by itself, from the environment.
3. **Upload** the flow JSON for the week. The flows ask for `claude-haiku-5-5`; the model box accepts names
   that aren't in its list.

## 4. Publishing the chat (Week 2 and the capstone)

Don't use Langflow's **Share → Embed into site** snippet as it comes. It puts a Langflow API key in the page,
and in 1.14 that key can do everything the user can: list global variables, create flows and run custom code
on the server. Langflow's **public flow** link doesn't help either: a public flow can't use the owner's global
variables, so the database and Claude steps fail.

Instead, deploy `pm-kit/widget-proxy` as a second, small Cloud Run service (from GL's image or the repo). It
serves the chat page and keeps the Langflow API key on the server. It runs one flow only, drops anything the
browser sends to change the flow, limits message length and rate, and can ask for a shared staff password.
Settings: `LANGFLOW_URL`, `LANGFLOW_API_KEY` (secret), `FLOW_ID`, `STAFF_PASSWORD` (secret, recommended),
`PAGE_TITLE`. Create the API key for a Langflow user that owns only the published flow.

Never publish the Week 5 agent this way: it writes to the database.

## Security notes for the course

- Langflow up to 1.12.8 has critical unauthenticated remote-code-execution bugs (fixed in 1.13.0). Pin 1.14.0
  or later, and check advisories before each cohort.
- Keep `LANGFLOW_AUTO_LOGIN=False`. With it on, every visitor is the admin.
- Learners pause or delete their Cloud Run services when the course ends.
