"""Board view and 30/60/90-day receipts forecast (Week 6).

A fixed sequence of plain functions. Code fetches and computes every number and runs the checks;
Claude only writes the summary paragraph from numbers it is given.

    fetch -> analyse -> forecast -> check -> (narrate, unless a check blocks) -> report
"""
import json
from datetime import date, timedelta

from core import db, llm
from core.data import AS_OF


# ---------------------------------------------------------------- fetch (read-only queries)
def _ledger(table, year):
    return db.rows(f"select month, line, amount from {table} where strftime('%Y', month)=?", (str(year),))


def _portfolio(year, through_month):
    return db.rows("""
        select coalesce(s.name, 'Unassigned') portfolio,
               sum(case when g.is_capital then 0 else g.amount end) receipts_ex_capital,
               sum(case when g.is_capital then g.amount else 0 end) capital
        from gifts g left join portfolio_assignments a on a.donor_id=g.donor_id and a.end_date is null
        left join staff s on s.id=a.staff_id
        where g.status='posted' and strftime('%Y', g.gift_date)=? and cast(strftime('%m', g.gift_date) as int)<=?
        group by 1 order by 2 desc""", (str(year), through_month))


def _one_off_between(start, end):
    return db.one("select coalesce(sum(amount),0) v from gifts where status='posted' and recurring_plan_id is null "
                  "and not is_capital and gift_date between ? and ?", (str(start), str(end)))["v"]


def fetch(as_of=AS_OF) -> dict:
    y, m = as_of.year, as_of.month
    ly = lambda d: d.replace(year=d.year - 1)
    return dict(
        actuals=_ledger("actuals", y), actuals_ly=_ledger("actuals", y - 1), budget=_ledger("budget", y),
        portfolio=_portfolio(y, m), portfolio_ly=_portfolio(y - 1, m),
        pipeline=db.rows("select amount, expected_date, probability from planned_asks where stage not like 'closed%'"),
        recurring=db.one("""select sum(case when status='active' then amount else 0 end) active_monthly,
                                   sum(case when status='failing' then amount else 0 end) failing_monthly,
                                   sum(status='failing') failing_plans from recurring_plans"""),
        cash=db.rows("select * from cash_forecast order by month"),
        ly_one_off={d: _one_off_between(ly(as_of + timedelta(days=1)), ly(as_of + timedelta(days=d)))
                    for d in (30, 60, 90)})


# ---------------------------------------------------------------- analyse
def _sum(rows, month_max, line):
    return sum(r["amount"] for r in rows if r["month"].month <= month_max and r["line"] == line)


def _pct(a, b):
    return round((a / b - 1) * 100, 1) if b else None


def analyse(d, as_of=AS_OF) -> dict:
    m = as_of.month
    lines = []
    for ln in sorted({r["line"] for r in d["budget"] if r["line"].startswith("rev_")}):
        a, b, l = (_sum(d[k], m, ln) for k in ("actuals", "budget", "actuals_ly"))
        lines.append(dict(line=ln, actual=round(a), budget=round(b), last_year=round(l), vs_budget=round(a - b),
                          vs_ly_pct=_pct(a, l)))
    tot = {k: sum(t[k] for t in lines) for k in ("actual", "budget", "last_year")}
    prev = {p["portfolio"]: p for p in d["portfolio_ly"]}
    ports = []
    for p in d["portfolio"]:
        q = prev.get(p["portfolio"], {"receipts_ex_capital": 0, "capital": 0})
        now, before = p["receipts_ex_capital"] + p["capital"], q["receipts_ex_capital"] + q["capital"]
        ports.append(dict(portfolio=p["portfolio"], ytd=round(now), last_year=round(before), change_pct=_pct(now, before),
                          change_ex_capital_pct=_pct(p["receipts_ex_capital"], q["receipts_ex_capital"]),
                          last_year_capital=round(q["capital"])))
    return dict(lines=lines, revenue=tot, vs_ly_pct=_pct(tot["actual"], tot["last_year"]),
                vs_budget=tot["actual"] - tot["budget"], portfolios=ports)


# ---------------------------------------------------------------- forecast
def forecast(d, as_of=AS_OF) -> dict:
    growth = sum(p["receipts_ex_capital"] for p in d["portfolio"]) / sum(p["receipts_ex_capital"] for p in d["portfolio_ly"])
    monthly = d["recurring"]["active_monthly"]
    windows, cum = {}, 0
    for i, days in enumerate((30, 60, 90)):
        end = as_of + timedelta(days=days)
        pipe = [p for p in d["pipeline"] if as_of < p["expected_date"] <= end]
        weighted = sum(p["amount"] * p["probability"] for p in pipe)
        base, rec = d["ly_one_off"][days] * growth, monthly * days / 30
        cum += d["cash"][i]["receipts"] if i < len(d["cash"]) else 0
        windows[days] = dict(low=round(rec * 0.95 + weighted * 0.5 + base * 0.85), expected=round(rec + weighted + base),
                             high=round(rec + sum(p["amount"] for p in pipe if p["probability"] >= 0.5) + base * 1.1),
                             spreadsheet=round(cum))
    return dict(windows=windows, growth=round(growth, 3))


# ---------------------------------------------------------------- check
def check(d, metrics, fc) -> tuple[list[str], bool]:
    if not d["actuals"]:
        return ["No actuals for this year, so the report is blocked."], True
    issues = []
    cap = next((l for l in metrics["lines"] if l["line"] == "rev_capital"), None)
    if cap and cap["budget"] > 0 and cap["actual"] == 0:
        issues.append(f"The budget assumed ${cap['budget']:,} of capital gifts this year; none has been received.")
    for p in metrics["portfolios"]:
        if p["change_pct"] is not None and p["change_pct"] < -15:
            note = f" Last year included a one-off capital gift of ${p['last_year_capital']:,}." if p["last_year_capital"] else ""
            issues.append(f"{p['portfolio']}'s portfolio is down {abs(p['change_pct'])}% year to date "
                          f"({p['change_ex_capital_pct']}% excluding capital).{note}")
    w = fc["windows"][30]
    if w["spreadsheet"] > w["high"] * 1.1:
        issues.append(f"Finance's spreadsheet expects ${w['spreadsheet']:,} in the next 30 days; "
                      f"this model's high case is ${w['high']:,}.")
    r = d["recurring"]
    if r["failing_plans"]:
        issues.append(f"{r['failing_plans']} monthly sponsorships (${r['failing_monthly']:,.0f} a month) are failing.")
    return issues, False


# ---------------------------------------------------------------- narrate (the only Claude step)
SYSTEM = """You write the one-paragraph summary for a small charity's board pack.
Use only the numbers in the JSON; do not calculate new ones. Plain English, 100-160 words.
Lead with the overall picture, then the main risk, then the forecast range."""


def narrate(metrics, fc, issues) -> str:
    w = fc["windows"]
    payload = dict(receipts_ytd=metrics["revenue"]["actual"], vs_last_year_pct=metrics["vs_ly_pct"],
                   vs_budget=metrics["vs_budget"], issues=issues, forecast=w)
    return llm.text("board_summary", SYSTEM, json.dumps(payload), offline=lambda: (
        f"Receipts to date are ${metrics['revenue']['actual']:,}, {metrics['vs_ly_pct']}% ahead of last year and "
        f"${metrics['vs_budget']:,} against budget. " + " ".join(issues[:2]) +
        f" We expect ${w[30]['low']:,} to ${w[30]['high']:,} in the next 30 days and "
        f"${w[90]['low']:,} to ${w[90]['high']:,} over 90 days."))


def board_view(as_of: date = AS_OF) -> dict:
    d = fetch(as_of)
    metrics = analyse(d, as_of)
    fc = forecast(d, as_of)
    issues, blocked = check(d, metrics, fc)
    summary = None if blocked else narrate(metrics, fc, issues)
    return dict(as_of=as_of, metrics=metrics, forecast=fc, issues=issues, blocked=blocked, summary=summary)
