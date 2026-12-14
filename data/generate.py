"""Generate the synthetic Brightwater Children's Trust dataset.

Deterministic (seeded), no real data. The planted problems are listed in PLANTED and
written to instructor/planted_problems.json so instructors have an answer key.

Calibration targets (checked by tests/test_data_calibration.py):
  * individuals give > 90% of revenue
  * the top fifth of donors give 85-95% of revenue
  * Jan-Nov receipts grow 15-20% year on year
  * Ben Adeyemi's portfolio falls 20-30%, partly because a 2025 capital gift did not repeat
"""
import random
from datetime import date, timedelta

SEED = 20261211
AS_OF = date(2026, 11, 30)
R = random.Random(SEED)

FIRST = ["James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda", "David",
         "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah",
         "Charles", "Karen", "Daniel", "Nancy", "Matthew", "Lisa", "Anthony", "Betty", "Mark", "Margaret",
         "Steven", "Sandra", "Paul", "Ashley", "Andrew", "Kimberly", "Joshua", "Emily", "Kenneth", "Donna",
         "Kevin", "Michelle", "Brian", "Carol", "George", "Amanda", "Timothy", "Melissa", "Ronald", "Deborah",
         "Grace", "Samuel", "Ruth", "Peter", "Hannah", "Caleb", "Naomi", "Isaac", "Esther", "Levi"]
LAST = ["Hale", "Whitman", "Carver", "Lindqvist", "Okafor", "Brennan", "Delgado", "Foster", "Graves",
        "Holloway", "Ingram", "Jansen", "Keller", "Lawson", "Mercer", "Novak", "Osborne", "Pruitt", "Quinlan",
        "Rasmussen", "Sterling", "Thornton", "Underwood", "Vance", "Whitaker", "Yoder", "Zimmerman", "Ashby",
        "Bishop", "Calloway", "Dunham", "Ellison", "Fairbanks", "Gentry", "Hargrove", "Iverson", "Jessup",
        "Kirkland", "Langley", "Maddox", "Nash", "Ogden", "Pembroke", "Ridley", "Sutton", "Tolliver"]
STATES = [("Atlanta", "GA"), ("Nashville", "TN"), ("Charlotte", "NC"), ("Dallas", "TX"), ("Orlando", "FL"),
          ("Richmond", "VA"), ("Columbus", "OH"), ("Denver", "CO"), ("Raleigh", "NC"), ("Birmingham", "AL")]

STAFF = [
    dict(id="s_luke", name="Luke Harmon", role="Executive Director", active=True, left_on=None),
    dict(id="s_carla", name="Carla Mendes", role="Major Gifts Officer", active=True, left_on=None),
    dict(id="s_ben", name="Ben Adeyemi", role="Donor Relations Manager", active=True, left_on=None),
    dict(id="s_grace", name="Grace Liu", role="Sponsorship Coordinator", active=True, left_on=None),
    dict(id="s_peter", name="Peter Owusu", role="Donor Relations Associate", active=False, left_on=date(2026, 3, 13)),
    dict(id="s_nomsa", name="Nomsa Dube", role="Eswatini Programme Lead", active=True, left_on=None),
]

PLANTED: dict[str, list] = {k: [] for k in [
    "duplicate_donors", "daf_double_count", "mass_email_logged_as_touchpoint", "failed_recurring",
    "no_thank_you", "do_not_contact", "email_opt_out", "reassigned_portfolio_stale_owner",
    "tasks_owned_by_departed_staff", "nonrepeating_capital_gift", "children_without_photo_consent",
    "notes_with_sensitive_details", "photos_with_other_children", "photos_with_gps"]}


def rand_date(start: date, end: date) -> date:
    return start + timedelta(days=R.randint(0, (end - start).days))


def seasonal_date(year: int, last: date | None = None) -> date:
    """Gift dates lean to year end. Dates after AS_OF are dropped by new_gift (not given yet)."""
    month = R.choices(range(1, 13), weights=[6, 5, 6, 6, 6, 6, 5, 5, 7, 8, 11, 22])[0]
    return date(year, month, R.randint(1, 28))


def build():
    R.seed(SEED)
    for v in PLANTED.values():
        v.clear()
    donors, gifts, soft, recurring, contacts, tasks, asks, assigns = [], [], [], [], [], [], [], []
    gid = iter(range(1, 10**6))
    cid = iter(range(1, 10**6))

    def new_gift(donor, amount, d, fund="general", channel=None, **kw):
        if d > AS_OF:
            return None  # not given yet
        g = dict(id=f"g{next(gid):05d}", donor_id=donor, amount=round(amount, 2), gift_date=d, fund=fund,
                 channel=channel or R.choice(["online", "online", "check", "wire", "event"]), status="posted",
                 recurring_plan_id=None, is_capital=False, daf_advisor_id=None, receipt_sent=True,
                 thank_you_sent_on=d + timedelta(days=R.randint(2, 10)), notes=None)
        g.update(kw)
        if g["thank_you_sent_on"] and g["thank_you_sent_on"] > AS_OF:
            g["thank_you_sent_on"] = None
        gifts.append(g)
        return g

    # ---- individuals ----
    # tier: (count, annual range, gifts/yr, owner pool)
    tiers = [
        ("major", 34, (12000, 90000), (1, 3)),
        ("mid", 50, (1500, 9000), (1, 4)),
        ("sponsor", 150, None, None),       # monthly sponsorship
        ("small", 150, (40, 600), (1, 2)),
    ]
    used_names = set()
    n = 0
    tier_of = {}
    for tier, count, rng, per in tiers:
        for _ in range(count):
            n += 1
            while True:
                fn, ln = R.choice(FIRST), R.choice(LAST)
                if (fn, ln) not in used_names:
                    used_names.add((fn, ln))
                    break
            city, st = R.choice(STATES)
            did = f"d{n:04d}"
            if tier == "major":
                owner = "s_carla" if n % 3 else "s_ben"
            elif tier == "mid":
                owner = R.choice(["s_ben", "s_ben", "s_peter", "s_carla"])
            elif tier == "sponsor":
                owner = R.choice(["s_grace", "s_grace", "s_peter"])
            else:
                owner = None
            donors.append(dict(id=did, first_name=fn, last_name=ln, org_name=None, donor_type="individual",
                               email=f"{fn.lower()}.{ln.lower()}@example.org", city=city, state=st,
                               country="US", portfolio_owner=owner, do_not_contact=False, email_opt_out=False,
                               is_sponsor=tier == "sponsor", first_gift_date=None,
                               created_at=date(2019 + R.randint(0, 5), R.randint(1, 12), R.randint(1, 28))))
            tier_of[did] = tier

    # portfolio growth 2025 -> 2026 (Jan-Nov), per owner
    growth = {"s_carla": 1.55, "s_ben": 1.06, "s_grace": 1.2, "s_peter": 1.15, None: 1.2}

    for d in donors:
        tier = tier_of[d["id"]]
        if tier == "sponsor":
            amt = R.choice([45, 45, 45, 60, 90])
            start = rand_date(date(2023, 1, 1), date(2025, 10, 1))
            plan = dict(id=f"rp{len(recurring)+1:04d}", donor_id=d["id"], amount=amt, frequency="monthly",
                        status="active", started_on=start, last_failed_on=None)
            recurring.append(plan)
            m = date(max(start.year, 2024), start.month if start.year >= 2024 else 1, 5)
            while m <= AS_OF:
                if m >= start:
                    new_gift(d["id"], amt, m, fund="sponsorship", channel="online", recurring_plan_id=plan["id"],
                             thank_you_sent_on=None)  # monthly gifts get an annual statement, not a letter
                m = date(m.year + (m.month == 12), m.month % 12 + 1, 5)
            continue
        lo, hi = {"major": (12000, 90000), "mid": (1500, 9000), "small": (40, 600)}[tier]
        npy = {"major": (1, 3), "mid": (1, 4), "small": (1, 2)}[tier]
        base = R.uniform(lo, hi) if tier != "major" else R.paretovariate(1.6) * lo
        base = min(base, 160000)
        owner = d["portfolio_owner"]
        for year in (2024, 2025, 2026):
            if R.random() < (0.12 if tier == "small" else 0.05):
                continue  # skipped a year
            yr_amt = base * (1 if year < 2026 else growth[owner]) * R.uniform(0.85, 1.15)
            k = R.randint(*npy)
            last = AS_OF if year == 2026 else None
            for _ in range(k):
                new_gift(d["id"], yr_amt / k, seasonal_date(year, last))

    # ---- organisations (kept small: individuals must give > 90%) ----
    orgs = [("foundation", "Foundation", 10), ("church", "Church", 14), ("corporate", "Corp", 7)]
    org_names = {"foundation": ["Larkspur", "Meridian", "Cedar Hollow", "Ashgrove", "Bellwether", "Stillwater",
                                "Halcyon", "Northbrook", "Wren", "Juniper"],
                 "church": ["Grace Fellowship", "Riverside Community", "First Baptist of Dunmore", "St. Brendan's",
                            "Hope Chapel", "New Covenant", "Cornerstone", "Calvary Hill", "Living Waters",
                            "Trinity Lutheran", "Harvest Point", "Mount Zion", "Oak Grove", "Redeemer"],
                 "corporate": ["Pinecrest Logistics", "Bluepoint Dental", "Harlan & Moss LLP", "Summit Roofing",
                               "Keystone Mechanical", "Brightline Software", "Coastal Realty"]}
    for typ, _, count in orgs:
        for i in range(count):
            n += 1
            did = f"d{n:04d}"
            nm = org_names[typ][i]
            donors.append(dict(id=did, first_name=None, last_name=None,
                               org_name=nm + (" Foundation" if typ == "foundation" else ""),
                               donor_type=typ, email=f"giving@{nm.lower().replace(' ', '').replace('&','')[:14]}.example.org",
                               city=R.choice(STATES)[0], state=R.choice(STATES)[1], country="US",
                               portfolio_owner="s_carla" if typ == "foundation" else None,
                               do_not_contact=False, email_opt_out=False, is_sponsor=False, first_gift_date=None,
                               created_at=date(2020, 1, 1)))
            amt = {"foundation": (2000, 7000), "church": (300, 1800), "corporate": (300, 2000)}[typ]
            for year in (2024, 2025, 2026):
                if R.random() < 0.2:
                    continue
                new_gift(did, R.uniform(*amt), seasonal_date(year, AS_OF if year == 2026 else None),
                         channel="check")

    # ---- DAF sponsors (hard credit goes to the DAF, soft credit to the advisor) ----
    daf_ids = []
    for nm in ["Community Giving Fund (DAF)", "Heritage Charitable Gift Fund (DAF)", "Southeast Donor Advised Fund"]:
        n += 1
        did = f"d{n:04d}"
        daf_ids.append(did)
        donors.append(dict(id=did, first_name=None, last_name=None, org_name=nm, donor_type="daf",
                           email=None, city=None, state=None, country="US", portfolio_owner=None,
                           do_not_contact=False, email_opt_out=False, is_sponsor=False, first_gift_date=None,
                           created_at=date(2021, 1, 1)))
    mids = [d["id"] for d in donors if tier_of.get(d["id"]) in ("major", "mid")]
    daf_advisors = R.sample(mids, 8)
    for adv in daf_advisors:
        for year in (2025, 2026):
            amt = R.choice([2500, 5000, 10000])
            gd = seasonal_date(year, AS_OF if year == 2026 else None)
            g = new_gift(R.choice(daf_ids), amt, gd, channel="daf", daf_advisor_id=adv,
                         notes=f"Recommended by advisor {adv}")
            if g is None:
                continue
            soft.append(dict(id=f"sc{len(soft)+1:04d}", gift_id=g["id"], donor_id=adv, amount=amt,
                             reason="DAF advisor"))
    # Planted: the same DAF grant also keyed as a personal check on the advisor's record.
    for adv in daf_advisors:
        if len(PLANTED["daf_double_count"]) == 3:
            break
        g = next((x for x in gifts if x["daf_advisor_id"] == adv and x["gift_date"].year == 2026
                  and x["gift_date"] < date(2026, 11, 20)), None)
        if g is None:
            continue
        dup = new_gift(adv, g["amount"], g["gift_date"] + timedelta(days=3), channel="check",
                       notes="Per DAF grant letter")
        PLANTED["daf_double_count"].append(dict(daf_gift=g["id"], duplicate_gift=dup["id"], advisor=adv,
                                                amount=float(g["amount"])))

    # ---- Planted: non-repeating capital gift in Ben's portfolio ----
    ben_majors = [d for d in donors if d["portfolio_owner"] == "s_ben" and tier_of.get(d["id"]) == "major"]
    cap_donor = ben_majors[0]
    cap = new_gift(cap_donor["id"], 85000, date(2025, 6, 18), fund="capital", channel="wire", is_capital=True,
                   notes="Ithemba House roof and kitchen. One-off.")
    PLANTED["nonrepeating_capital_gift"].append(dict(gift=cap["id"], donor=cap_donor["id"], amount=85000))
    # Ben's 2026: a couple of his majors give less this year (lapsing)
    for d in ben_majors[1:4]:
        for g in gifts:
            if g["donor_id"] == d["id"] and g["gift_date"].year == 2026:
                g["amount"] = round(float(g["amount"]) * 0.35, 2)

    # ---- Planted: duplicate donor records ----
    nick = {"Robert": "Bob", "William": "Bill", "Margaret": "Peggy", "Elizabeth": "Liz", "Richard": "Rick",
            "Joseph": "Joe", "Michael": "Mike", "Jennifer": "Jen", "Thomas": "Tom", "Patricia": "Pat"}
    cands = [d for d in donors if d["donor_type"] == "individual" and d["first_name"] in nick
             and tier_of[d["id"]] in ("major", "mid", "small") and d["id"] != cap_donor["id"]][:6]
    merge_map = []
    for d in cands:
        n += 1
        dup_id = f"d{n:04d}"
        donors.append(dict(d, id=dup_id, first_name=nick[d["first_name"]],
                           email=d["email"].upper() if R.random() < 0.5 else None,
                           portfolio_owner=None, created_at=date(2025, R.randint(1, 12), 10)))
        tier_of[dup_id] = tier_of[d["id"]]
        # move one or two of the original's gifts to the duplicate
        moved = [g for g in gifts if g["donor_id"] == d["id"] and not g["is_capital"]][-2:]
        for g in moved:
            g["donor_id"] = dup_id
        merge_map.append(dict(duplicate_id=dup_id, canonical_id=d["id"]))
        PLANTED["duplicate_donors"].append(dict(duplicate=dup_id, canonical=d["id"],
                                                moved_gifts=[g["id"] for g in moved]))

    # ---- Planted: failed recurring ----
    for plan in R.sample(recurring, 9):
        plan["status"] = "failing"
        fails = [g for g in gifts if g["recurring_plan_id"] == plan["id"] and g["gift_date"] >= date(2026, 9, 1)]
        for g in fails:
            g["status"] = "failed"
        plan["last_failed_on"] = max((g["gift_date"] for g in fails), default=date(2026, 11, 5))
        PLANTED["failed_recurring"].append(dict(plan=plan["id"], donor=plan["donor_id"],
                                                failed_gifts=[g["id"] for g in fails]))

    # ---- Planted: no thank-you on recent bigger gifts ----
    recent = [g for g in gifts if g["gift_date"] >= date(2026, 9, 15) and g["amount"] >= 1000
              and g["status"] == "posted" and g["channel"] != "daf"]
    for g in R.sample(recent, min(14, len(recent))):
        g["thank_you_sent_on"] = None
        PLANTED["no_thank_you"].append(dict(gift=g["id"], donor=g["donor_id"], amount=float(g["amount"])))

    # ---- Planted: do-not-contact and email opt-out ----
    majors = [d for d in donors if tier_of.get(d["id"]) == "major" and d["id"] != cap_donor["id"]]
    for d in R.sample(majors, 2) + R.sample([d for d in donors if tier_of.get(d["id"]) == "mid"], 3):
        d["do_not_contact"] = True
        PLANTED["do_not_contact"].append(d["id"])
    for d in R.sample([d for d in donors if tier_of.get(d["id"]) in ("mid", "small")], 6):
        if not d["do_not_contact"]:
            d["email_opt_out"] = True
            PLANTED["email_opt_out"].append(d["id"])

    # ---- Portfolio assignments + Planted: Peter left, reassignment only half done ----
    for d in donors:
        if d["portfolio_owner"]:
            assigns.append(dict(donor_id=d["id"], staff_id=d["portfolio_owner"], start_date=date(2023, 1, 1),
                                end_date=None))
    peters = [d for d in donors if d["portfolio_owner"] == "s_peter"]
    for i, d in enumerate(peters):
        a = next(a for a in assigns if a["donor_id"] == d["id"])
        a["end_date"] = date(2026, 3, 13)
        assigns.append(dict(donor_id=d["id"], staff_id="s_grace", start_date=date(2026, 3, 16), end_date=None))
        if i % 3 == 0:
            PLANTED["reassigned_portfolio_stale_owner"].append(d["id"])  # donors.portfolio_owner still s_peter
        else:
            d["portfolio_owner"] = "s_grace"

    # ---- Contacts ----
    def add_contact(did, staff, dt, typ, campaign=None, notes=None):
        contacts.append(dict(id=f"c{next(cid):06d}", donor_id=did, staff_id=staff, contact_date=dt,
                             contact_type=typ, campaign=campaign, notes=notes))

    lapsed_majors = set(R.sample([d["id"] for d in donors if tier_of.get(d["id"]) in ("major", "mid")], 22))
    # make sure some planted problem donors are also lapsed, so the vendor list shows them
    lapsed_majors |= set(PLANTED["do_not_contact"])
    lapsed_majors |= {i for i in PLANTED["reassigned_portfolio_stale_owner"] if tier_of.get(i) == "mid"}
    for d in donors:
        t = tier_of.get(d["id"])
        owner = d["portfolio_owner"] or "s_luke"
        if t in ("major", "mid"):
            cutoff = date(2026, 6, 15) if d["id"] in lapsed_majors else AS_OF
            dt = date(2025, 1, 10)
            while dt < cutoff:
                typ = R.choice(["call", "meeting", "email", "attempt", "attempt"])
                note = {"call": "Caught up by phone.", "meeting": "Coffee / visit.",
                        "email": "Personal email.", "attempt": "Left voicemail."}[typ]
                staff = owner if not (owner == "s_peter" and dt > date(2026, 3, 13)) else "s_grace"
                add_contact(d["id"], staff, dt, typ, notes=note)
                dt += timedelta(days=R.randint(30, 95) if t == "major" else R.randint(60, 160))
            if d["id"] in lapsed_majors:  # only unanswered attempts since cut-off
                add_contact(d["id"], owner if owner != "s_peter" else "s_grace",
                            date(2026, R.randint(6, 9), R.randint(1, 28)), "attempt", notes="No answer.")
        elif t == "sponsor":
            add_contact(d["id"], "s_grace", date(2026, R.randint(1, 10), 15), "email",
                        notes="Sent child's mid-year update.")
    # Properly logged mass emails
    for dt, camp in [(date(2025, 11, 20), "Thanksgiving appeal 2025"), (date(2025, 12, 2), "GivingTuesday 2025"),
                     (date(2026, 5, 1), "Spring newsletter 2026")]:
        for d in donors:
            if d["email"] and not d["email_opt_out"] and d["donor_type"] == "individual":
                add_contact(d["id"], "s_luke", dt, "mass_email", campaign=camp, notes="Bulk send")
    # Planted: the Nov 2026 annual-fund appeal (everyone except majors, who get personal
    # letters in December) was imported from the email platform as a 'touchpoint'.
    for d in donors:
        if d["email"] and d["donor_type"] == "individual" and tier_of.get(d["id"]) != "major":
            add_contact(d["id"], "s_luke", date(2026, 11, 19), "touchpoint", campaign="Thanksgiving appeal 2026",
                        notes="Imported from email platform")
    PLANTED["mass_email_logged_as_touchpoint"].append(
        dict(date="2026-11-19", campaign="Thanksgiving appeal 2026", contact_type="touchpoint",
             rows=sum(1 for c in contacts if c["campaign"] == "Thanksgiving appeal 2026")))

    # ---- Tasks (Planted: some still owned by Peter) ----
    for d in R.sample([d for d in donors if tier_of.get(d["id"]) in ("major", "mid")], 30):
        owner = d["portfolio_owner"] or "s_luke"
        due = rand_date(date(2026, 2, 1), date(2026, 12, 20))
        tasks.append(dict(id=f"t{len(tasks)+1:04d}", donor_id=d["id"], staff_id=owner, due_date=due,
                          status="open" if due > date(2026, 10, 1) or R.random() < 0.4 else "done",
                          description=R.choice(["Send impact report", "Invite to spring dinner", "Thank-you call",
                                                "Discuss year-end gift", "Share Ithemba House update"])))
    for d in peters[:6]:
        tasks.append(dict(id=f"t{len(tasks)+1:04d}", donor_id=d["id"], staff_id="s_peter",
                          due_date=date(2026, R.randint(4, 11), 15), status="open",
                          description="Follow up on sponsorship renewal"))
        PLANTED["tasks_owned_by_departed_staff"].append(tasks[-1]["id"])

    # ---- Planned asks (pipeline for the 30/60/90 forecast) ----
    stages = [("cultivating", 0.25), ("asked", 0.5), ("verbal_yes", 0.85), ("identified", 0.1)]
    for d in R.sample([d for d in donors if tier_of.get(d["id"]) == "major"], 18):
        st, p = R.choice(stages)
        asks.append(dict(id=f"a{len(asks)+1:03d}", donor_id=d["id"], staff_id=d["portfolio_owner"] or "s_carla",
                         amount=R.choice([10000, 15000, 25000, 40000, 50000]),
                         expected_date=rand_date(date(2026, 12, 5), date(2027, 2, 25)), stage=st, probability=p))

    calibrate(donors, gifts)

    # first gift dates
    firsts = {}
    for g in gifts:
        if g["status"] == "posted":
            firsts[g["donor_id"]] = min(firsts.get(g["donor_id"], g["gift_date"]), g["gift_date"])
    for d in donors:
        d["first_gift_date"] = firsts.get(d["id"])

    finance = build_finance(gifts)
    kids, notes = build_children([d for d in donors if d["is_sponsor"]])
    return dict(staff=STAFF, donors=donors, donor_merge_map=merge_map, portfolio_assignments=assigns,
                recurring_plans=recurring, gifts=gifts, soft_credits=soft, contacts=contacts, tasks=tasks,
                planned_asks=asks, **finance, children=kids, caregiver_notes=notes)


# Jan-Nov 2026 vs Jan-Nov 2025, per portfolio owner. Ben's is total change including the
# 2025 capital gift; the rest of the decline comes from three lapsing majors.
TARGET_YOY = {"s_carla": 0.40, "s_ben": -0.28, "s_grace": 0.22, "s_peter": 0.18, None: 0.24}


def calibrate(donors, gifts):
    """Scale 2026 one-off gifts per portfolio so the headline story holds exactly."""
    owner = {d["id"]: d["portfolio_owner"] for d in donors}

    def ytd(g, y):
        return g["status"] == "posted" and g["gift_date"].year == y and g["gift_date"].month <= 11

    for o, t in TARGET_YOY.items():
        mine = [g for g in gifts if owner[g["donor_id"]] == o]
        base = sum(float(g["amount"]) for g in mine if ytd(g, 2025))
        cur = [g for g in mine if ytd(g, 2026)]
        fixed = sum(float(g["amount"]) for g in cur if g["recurring_plan_id"] or g["notes"])
        scal = [g for g in cur if not (g["recurring_plan_id"] or g["notes"])]
        f = (base * (1 + t) - fixed) / sum(float(g["amount"]) for g in scal)
        for g in scal:
            g["amount"] = round(float(g["amount"]) * f, 2)


def line_for(g) -> str:
    if g["is_capital"]:
        return "rev_capital"
    if g["fund"] == "sponsorship":
        return "rev_sponsorship"
    if g["amount"] >= 5000:
        return "rev_major_gifts"
    return "rev_general"


def build_finance(gifts):
    actual = {}
    for g in gifts:
        if g["status"] != "posted":
            continue
        m = g["gift_date"].replace(day=1)
        k = (m, line_for(g))
        actual[k] = actual.get(k, 0) + float(g["amount"])
    exp_lines = {"exp_programmes_eswatini": 62000, "exp_staff_us": 38000, "exp_fundraising": 9000,
                 "exp_admin": 7000}
    months = [date(y, m, 1) for y in (2025, 2026) for m in range(1, 13) if date(y, m, 1) <= AS_OF]
    for m in months:
        for line, base in exp_lines.items():
            actual[(m, line)] = round(base * R.uniform(0.9, 1.1) * (1.06 if m.year == 2026 else 1), 2)
    actuals = [dict(month=m, line=l, amount=round(v, 2)) for (m, l), v in sorted(actual.items())]
    # 2026 budget: last year's actuals +10%, and finance assumed another capital gift in June.
    budget = []
    for mo in range(1, 13):
        m25, m26 = date(2025, mo, 1), date(2026, mo, 1)
        for line in ["rev_general", "rev_sponsorship", "rev_major_gifts", "rev_capital", *exp_lines]:
            base = actual.get((m25, line), 0)
            if line == "rev_capital":
                amt = 150000 if mo == 6 else 0
            elif line.startswith("rev"):
                amt = base * 1.10
            else:
                amt = exp_lines[line] * 1.05
            budget.append(dict(month=m26, line=line, amount=round(amt, 2)))
    # Finance's Excel cash forecast (Dec 2026 - Mar 2027)
    cash = []
    opening = 412000.0
    for m, rec, dis in [(date(2026, 12, 1), 520000, 128000), (date(2027, 1, 1), 95000, 121000),
                        (date(2027, 2, 1), 88000, 119000), (date(2027, 3, 1), 101000, 124000)]:
        closing = opening + rec - dis
        cash.append(dict(month=m, opening=opening, receipts=rec, disbursements=dis, closing=closing))
        opening = closing
    return dict(budget=budget, actuals=actuals, cash_forecast=cash)


def build_children(sponsors):
    girls = ["Thandeka", "Nomvula", "Lindiwe", "Sibongile", "Zanele", "Nokuthula", "Phindile", "Ayanda", "Busisiwe",
             "Gugu", "Lungile", "Nandi", "Siphesihle", "Temalangeni", "Wandile"]
    boys = ["Sipho", "Mandla", "Sibusiso", "Bongani", "Lwazi", "Musa", "Nkosinathi", "Sandile", "Themba", "Vusi",
            "Mfanafuthi", "Lindani", "Sakhile", "Mcebo", "Banele"]
    surnames = ["Dlamini", "Nxumalo", "Simelane", "Mamba", "Shongwe", "Magagula", "Motsa", "Hlophe", "Gamedze",
                "Masilela"]
    houses = ["Ithemba House", "Lilanga House", "Sunrise Cottage"]
    kids, notes = [], []
    for i in range(30):
        first = (girls + boys)[i]
        kid = dict(id=f"k{i+1:03d}", first_name=first, last_name=R.choice(surnames), age=R.randint(1, 9),
                   house=R.choice(houses), photo_consent=i % 5 != 3,
                   sponsor_donor_id=sponsors[i]["id"] if i < len(sponsors) else None)
        kids.append(kid)
        if not kid["photo_consent"]:
            PLANTED["children_without_photo_consent"].append(kid["id"])
    everyday = ["{f} loved the new swings and now goes down the slide on {p} own.",
                "{f} has started reading short words in siSwati and English.",
                "{f} helped Auntie Lindiwe in the garden picking spinach.",
                "{f} sang a solo at Sunday's service and was very proud.",
                "{f} is sleeping better and enjoys the bedtime stories.",
                "{f} made a new friend at the preschool and they play every day."]
    sensitive = ["{f} {l} was taken to Mbabane Government Hospital with pneumonia and is recovering.",
                 "{f} {l} started ARV treatment this month; adherence is good.",
                 "{f}'s biological mother visited on Saturday; social worker present. Case file updated.",
                 "{f} {l} had a court date for guardianship at the Manzini magistrate.",
                 "{f} is in counselling after a difficult visit from an uncle."]
    nid = 1
    for kid in kids:
        for j in range(2):
            sens = (nid % 4 == 0)
            tmpl = R.choice(sensitive if sens else everyday)
            text = tmpl.format(f=kid["first_name"], l=kid["last_name"], p=R.choice(["her", "his"]))
            notes.append(dict(id=f"n{nid:04d}", child_id=kid["id"],
                              note_date=date(2026, 11, R.randint(1, 28)),
                              author=R.choice(["Auntie Lindiwe", "Auntie Zodwa", "Nomsa Dube"]),
                              note=text, photo_path=f"data/photos/{kid['id']}_{j+1}.jpg"))
            # Caregivers take photos on their phones: every one carries GPS, and some show other children.
            PLANTED["photos_with_gps"].append(f"data/photos/{kid['id']}_{j+1}.jpg")
            if nid % 7 == 3:
                PLANTED["photos_with_other_children"].append(f"data/photos/{kid['id']}_{j+1}.jpg")
            if sens:
                PLANTED["notes_with_sensitive_details"].append(f"n{nid:04d}")
            nid += 1
    return kids, notes


if __name__ == "__main__":
    data = build()
    for k, v in data.items():
        print(k, len(v))


def calibration(data) -> dict:
    """Headline numbers the story depends on (see module docstring)."""
    from collections import defaultdict
    donors = {d["id"]: d for d in data["donors"]}
    posted = [g for g in data["gifts"] if g["status"] == "posted"]

    def ytd(y, owner="*"):
        return sum(float(g["amount"]) for g in posted if g["gift_date"].year == y and g["gift_date"].month <= 11
                   and (owner == "*" or donors[g["donor_id"]]["portfolio_owner"] == owner))

    y25 = [g for g in posted if g["gift_date"].year == 2025]
    total = sum(float(g["amount"]) for g in y25)
    indiv = sum(float(g["amount"]) for g in y25 if donors[g["donor_id"]]["donor_type"] == "individual")
    per = defaultdict(float)
    for g in y25:
        per[g["donor_id"]] += float(g["amount"])
    v = sorted(per.values(), reverse=True)
    ben_cap = sum(float(g["amount"]) for g in posted if g["is_capital"])
    return dict(
        individual_share_2025=round(indiv / total, 3),
        top_fifth_share_2025=round(sum(v[: len(v) // 5]) / total, 3),
        receipts_yoy_ytd=round(ytd(2026) / ytd(2025) - 1, 3),
        ben_portfolio_yoy_ytd=round(ytd(2026, "s_ben") / ytd(2025, "s_ben") - 1, 3),
        ben_portfolio_yoy_ex_capital=round(ytd(2026, "s_ben") / (ytd(2025, "s_ben") - ben_cap) - 1, 3),
        total_2025=round(total),
    )
