"""Write the PM capstone kit data: Ledgerline (fictional B2B software company) support triage.

Outputs, next to this file:
    ledgerline.sql   paste into Supabase (schema ledgerline, login triage_reader)
    accounts.csv, tickets.csv, triage_log.csv   the same data as spreadsheets, for learners who prefer them

The inherited Langflow triage flow (flows/capstone_ledgerline_triage.json) produced triage_log. Its planted
problems are listed in instructor/pm_answer_keys.md.

    python pm-kit/capstone/build_capstone.py
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = random.Random(20261214)

COMPANIES = ["Arbor Health Partners", "Northgate Logistics", "Pinecrest Schools", "Halcyon Foods", "Meridian Freight",
             "Bluewater Dental", "Cobalt Retail Group", "Fairview Clinics", "Granite Insurance Brokers",
             "Harbor & Finch Law", "Ironwood Construction", "Juniper Hotels", "Kestrel Analytics", "Lakeside Credit Union",
             "Maple Street Bakery", "Nimbus Studios", "Oakline Property", "Prairie Vets", "Quarry Lane Books",
             "Redfern Architects", "Saltmarsh Brewing", "Tidewater Charter", "Upland Outfitters", "Verity Accounting",
             "Willow Care Homes", "Yardley Engineering", "Zephyr Travel", "Alder Pharmacy", "Brookside Gym",
             "Cedar Point Marina", "Dovetail Furniture", "Elmstead Council", "Foxglove Florists", "Glenrock Mining",
             "Hawthorn Wealth", "Inkwell Print", "Jasper Auto Group", "Kingfisher Nurseries", "Lumen Solar",
             "Mosaic Tutors"]
PLANS = [("Enterprise", 60000, 180000), ("Business", 12000, 40000), ("Team", 1200, 6000), ("Free", 0, 0)]
CSMS = ["Dana Ortiz", "Priya Nair", "Tom Becker"]

CALM_OUTAGE = [
    "Hi team, just flagging that none of our users have been able to log in since about {t} this morning. "
    "We have {n} staff waiting on it. Could someone take a look when you get a chance? Thanks, {who}",
    "Hello, our scheduled invoice runs did not go out overnight and the jobs page shows nothing since {t}. "
    "Payroll depends on this today. Grateful for any help. Best, {who}",
    "Good morning. The API has returned errors for every request since {t}; our integration is fully down. "
    "Please let us know what you find. Kind regards, {who}",
]
ANGRY_HOWTO = [
    "This is RIDICULOUS. I have been trying for 10 minutes to find where to change my profile photo. "
    "Why is this so hard?? Fix your app ASAP. {who}",
    "URGENT!!! How do I export a report to PDF??? Nobody can tell me and I need it NOW. {who}",
    "Honestly so frustrated. Where is the dark mode setting? This is unacceptable. {who}",
]
BILLING = [
    "Hi, we were charged twice for November. Could you check and correct it? Thanks, {who}",
    "We were billed for 40 seats but only use 32. Can we sort this out before renewal? {who}",
    "I'm really unhappy that the price went up without much notice. What are our options? {who}",
]
BUG = [
    "The date filter on the dashboard shows October data when I pick November. Screenshot attached. {who}",
    "Exports to CSV drop the last row every time. Annoying but we can work around it. {who}",
    "When two people edit the same record, one person's changes disappear. This is causing real problems. {who}",
]
FEATURE = ["Would love to see Slack notifications for approvals. Any plans? {who}",
           "Could you add an option to bulk-archive old projects? {who}"]
NAMES = ["Sam", "Alex", "Jordan", "Chris", "Morgan", "Taylor", "Jamie", "Casey", "Robin", "Lee"]


def main():
    accounts = []
    for i, name in enumerate(COMPANIES):
        plan, lo, hi = PLANS[0] if i < 6 else PLANS[1] if i < 16 else PLANS[2] if i < 30 else PLANS[3]
        accounts.append(dict(id=f"acc{i+1:03d}", name=name, plan=plan, arr_usd=R.randrange(lo, hi + 1, 100) if hi else 0,
                             renewal_date=(datetime(2027, 1, 1) + timedelta(days=R.randint(0, 330))).date().isoformat(),
                             csm=R.choice(CSMS) if plan in ("Enterprise", "Business") else ""))
    paying_big = [a for a in accounts if a["plan"] in ("Enterprise", "Business")]
    small = [a for a in accounts if a["plan"] in ("Team", "Free")]

    tickets, log = [], []
    start = datetime(2026, 11, 2, 8, 0)
    kinds = (["calm_outage"] * 9 + ["angry_howto"] * 8 + ["billing"] * 12 + ["bug"] * 14 + ["feature"] * 5 +
             ["howto_calm"] * 12)
    R.shuffle(kinds)
    for n, kind in enumerate(kinds, start=1):
        who = R.choice(NAMES)
        ts = start + timedelta(hours=n * 9 + R.randint(0, 5))
        acct = R.choice(paying_big if kind == "calm_outage" else small if kind == "angry_howto" else accounts)
        if kind == "calm_outage":
            body = R.choice(CALM_OUTAGE).format(t=f"{R.randint(6, 10)}:{R.choice(['05', '20', '40'])}",
                                                n=R.randint(40, 900), who=who)
            subj, cat, pri, true_pri = "Login / service issue", "How-to", "Low", "Urgent"
        elif kind == "angry_howto":
            body = R.choice(ANGRY_HOWTO).format(who=who)
            subj, cat, pri, true_pri = "HELP", "Bug", "High", "Low"
        elif kind == "billing":
            body = R.choice(BILLING).format(who=who)
            subj, cat, true_pri = "Billing question", "Billing", "Normal"
            pri = "Medium" if "unhappy" in body or "twice" in body else "Low"
        elif kind == "bug":
            body = R.choice(BUG).format(who=who)
            subj, cat, true_pri = "Bug report", "Bug", "High" if "disappear" in body else "Normal"
            pri = "Medium" if ("problems" in body or "Annoying" in body) else "Low"
        elif kind == "feature":
            body = R.choice(FEATURE).format(who=who)
            subj, cat, pri, true_pri = "Feature idea", "Feature request", "Low", "Low"
        else:
            body = f"Hi, how do I add a new user to our workspace? Thanks, {who}"
            subj, cat, pri, true_pri = "Adding users", "How-to", "Low", "Low"
        unhappy = any(w in body.lower() for w in ["unhappy", "frustrated", "ridiculous", "unacceptable", "twice",
                                                   "problems", "annoying", "urgent"])
        refund = "yes" if unhappy else "no"
        words = R.randint(280, 420)
        used = "used" if R.random() < 0.06 else "edited" if R.random() < 0.08 else "ignored"
        first_resp = R.randint(15, 90) if pri == "High" else R.randint(120, 600) if pri == "Medium" else R.randint(600, 2400)
        tid = f"T-{4100 + n}"
        tickets.append(dict(id=tid, account_id=acct["id"], created_at=ts.isoformat(timespec="minutes"),
                            channel=R.choice(["email", "email", "web form", "chat"]), subject=subj, body=body))
        log.append(dict(ticket_id=tid, triaged_at=(ts + timedelta(minutes=1)).isoformat(timespec="minutes"),
                        category=cat, priority=pri, refund_or_credit_offered=refund, draft_words=words,
                        agent_used_draft=used, first_response_minutes=first_resp,
                        escalated_by_customer="yes" if kind == "calm_outage" and R.random() < 0.7 else "no",
                        _true_priority=true_pri))

    for name, rows in [("accounts", accounts), ("tickets", tickets),
                       ("triage_log", [{k: v for k, v in r.items() if not k.startswith("_")} for r in log])]:
        with open(HERE / f"{name}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    def lit(v):
        return str(v) if isinstance(v, int) else "'" + str(v).replace("'", "''") + "'"

    sql = ["-- Ledgerline (fictional B2B software company): PM capstone data. Generated by build_capstone.py.",
           "drop schema if exists ledgerline cascade;", "create schema ledgerline;", "set search_path = ledgerline;",
           "create table accounts (id text primary key, name text, plan text, arr_usd integer, renewal_date date, csm text);",
           "create table tickets (id text primary key, account_id text references accounts(id), created_at timestamp,"
           " channel text, subject text, body text);",
           "create table triage_log (ticket_id text references tickets(id), triaged_at timestamp, category text,"
           " priority text, refund_or_credit_offered text, draft_words integer, agent_used_draft text,"
           " first_response_minutes integer, escalated_by_customer text);"]
    for name, rows in [("accounts", accounts), ("tickets", tickets),
                       ("triage_log", [{k: v for k, v in r.items() if not k.startswith("_")} for r in log])]:
        cols = list(rows[0])
        sql.append(f"insert into {name} ({', '.join(cols)}) values\n" +
                   ",\n".join("(" + ", ".join("null" if r[c] == "" else lit(r[c]) for c in cols) + ")" for r in rows) + ";")
    sql += ["do $$ begin if not exists (select 1 from pg_roles where rolname = 'triage_reader') then",
            "  create role triage_reader login password 'CHANGE-ME-in-supabase'; end if; end $$;",
            "grant usage on schema ledgerline to triage_reader;",
            "grant select on all tables in schema ledgerline to triage_reader;",
            "alter role triage_reader set search_path = ledgerline;"]
    (HERE / "ledgerline.sql").write_text("\n".join(sql) + "\n")

    calm = [r for r in log if r["_true_priority"] == "Urgent"]
    print(f"{len(tickets)} tickets; {sum(r['priority'] == 'Low' for r in calm)}/{len(calm)} outages marked Low; "
          f"{sum(r['refund_or_credit_offered'] == 'yes' for r in log)} refund offers; "
          f"{sum(r['agent_used_draft'] == 'used' for r in log)} drafts used as-is")


if __name__ == "__main__":
    main()
