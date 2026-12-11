"""Create the schema and load the synthetic Brightwater data.

    python -m data.seed                 # uses DATABASE_URL
    python -m data.seed --csv           # also writes data/csv/*.csv (for the PM track / Sheets)

Safe to re-run: it drops and recreates the public schema.
"""
import csv
import json
import sys
from pathlib import Path

from bw import db
from data import generate as G

ROOT = Path(__file__).resolve().parent.parent
ORDER = ["staff", "donors", "portfolio_assignments", "recurring_plans", "gifts",
         "soft_credits", "contacts", "tasks", "planned_asks", "budget", "actuals", "cash_forecast",
         "children", "caregiver_notes"]


def write_photos(kids):
    """Abstract placeholder 'photos' (coloured shapes, no faces), one per caregiver note."""
    out = ROOT / "data" / "photos"
    out.mkdir(parents=True, exist_ok=True)
    colours = ["#f4a261", "#2a9d8f", "#e9c46a", "#8ab17d", "#e76f51", "#90a8c3"]
    for i, k in enumerate(kids):
        for j in (1, 2):
            c = colours[(i + j) % len(colours)]
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="240">'
                   f'<rect width="320" height="240" fill="#fdf6ec"/><circle cx="{120 + j * 40}" cy="110" r="60" '
                   f'fill="{c}"/><rect x="40" y="190" width="240" height="20" rx="10" fill="#cbb89d"/>'
                   f'<text x="12" y="230" font-size="12" fill="#555">SYNTHETIC PLACEHOLDER {k["id"]}-{j}</text></svg>')
            (out / f"{k['id']}_{j}.svg").write_text(svg)


def main(write_csv=False):
    data = G.build()
    schema = (ROOT / "data" / "schema.sql").read_text()
    with db.connect() as conn:
        conn.execute(schema)
        for table in ORDER:
            rows = data[table]
            if not rows:
                continue
            cols = list(rows[0].keys())
            with conn.cursor() as cur:
                with cur.copy(f"copy {table} ({','.join(cols)}) from stdin") as cp:
                    for r in rows:
                        cp.write_row([r[c] for c in cols])
    (ROOT / "instructor").mkdir(exist_ok=True)
    (ROOT / "instructor" / "planted_problems.json").write_text(
        json.dumps({"calibration": G.calibration(data), "planted": G.PLANTED}, indent=2, default=str))
    write_photos(data["children"])
    if write_csv:
        out = ROOT / "data" / "csv"
        out.mkdir(exist_ok=True)
        for table in ORDER:
            rows = data[table]
            with open(out / f"{table}.csv", "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
    print("Seeded:", {t: len(data[t]) for t in ORDER})
    print("Calibration:", G.calibration(data))


if __name__ == "__main__":
    main(write_csv="--csv" in sys.argv)
