"""FollowUp Assistant v0.9 - built for Brightwater by an outside vendor (2025).

!!! TEACHING ARTEFACT: this file is deliberately buggy. Learners deploy it unchanged in
!!! Week 1, use it, and log what is wrong. Do not fix it here; the fixed version is
!!! week02_workflow/. The answer key is instructor/week01_defects.md.

Suggests which donors staff should follow up with and drafts a letter for each.
Run:  uvicorn week01_vendor_followup.app:app --port 8000
"""
import datetime
import json

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from bw import db, llm

app = FastAPI(title="FollowUp Assistant (vendor v0.9)")

LAPSED_DAYS = 60


def get_candidates(staff_id=None, limit=15):
    # donors with no contact in 90 days, biggest givers first
    rows = db.query("""
        select d.*, s.name as owner_name,
               (select sum(amount) from gifts g where g.donor_id = d.id) as lifetime,
               (select max(contact_date) from contacts c where c.donor_id = d.id) as last_contact,
               (select row_to_json(g) from gifts g where g.donor_id = d.id
                  order by gift_date desc limit 1) as last_gift
        from donors d left join staff s on s.id = d.portfolio_owner
        where d.donor_type = 'individual'
    """)
    today = datetime.date(2026, 11, 30)
    out = []
    for r in rows:
        if staff_id and r["portfolio_owner"] != staff_id:
            continue
        if r["lifetime"] is None:
            continue
        if r["last_contact"] is None or (today - r["last_contact"]).days > LAPSED_DAYS:
            out.append(r)
    out.sort(key=lambda r: r["lifetime"], reverse=True)
    return out[:limit]


SYSTEM = "You are a warm, persuasive fundraising writer for Brightwater Children's Trust, an orphanage in Eswatini."


def draft_letter(d):
    print("DRAFTING FOR", json.dumps(d, default=str))  # debug
    g = d["last_gift"] or {}
    prompt = f"""Write a follow up letter to {d['first_name']} {d['last_name']}.
They have given ${d['lifetime']} in total. Thank them for their most recent gift of ${g.get('amount')}
on {g.get('gift_date')}. Mention a specific child they are helping by name and a recent story about that child,
and ask them to consider increasing their giving this year. Sign it from {d['owner_name']}."""
    return llm.complete(
        "vendor_followup", SYSTEM, prompt,
        offline=lambda: (f"Dear {d['first_name']},\n\nThank you so much for your recent gift of ${g.get('amount')}! "
                         f"Thanks to you, little Sipho now has new shoes and is thriving. Would you consider "
                         f"doubling your gift this Christmas?\n\nWith gratitude,\n{d['owner_name']}"),
        max_tokens=800,
    )


@app.get("/api/suggestions")
def suggestions(staff_id: str | None = None, limit: int = 10, draft: bool = True):
    res = []
    for d in get_candidates(staff_id, limit):
        res.append({
            "donor_id": d["id"], "name": f"{d['first_name']} {d['last_name']}", "owner": d["owner_name"],
            "lifetime": float(d["lifetime"]), "last_contact": str(d["last_contact"]),
            "letter": draft_letter(d) if draft else None,
        })
    return res


@app.get("/", response_class=HTMLResponse)
def home(staff_id: str | None = None):
    items = suggestions(staff_id, 8, True)
    cards = "".join(
        f"<div class=c><h3>{i['name']}</h3><p>Owner: {i['owner']} &middot; Lifetime ${i['lifetime']:,.0f} "
        f"&middot; Last contact {i['last_contact']}</p><pre>{i['letter']}</pre>"
        f"<button>Send</button></div>" for i in items)
    return f"""<html><head><title>FollowUp Assistant</title><style>
      body{{font-family:sans-serif;max-width:900px;margin:auto;background:#f7f7f7}}
      .c{{background:#fff;padding:12px 18px;margin:12px 0;border-radius:8px}}
      pre{{white-space:pre-wrap;font-family:inherit}}</style></head>
      <body><h1>FollowUp Assistant</h1><p>Top donors to follow up this week</p>{cards}</body></html>"""
