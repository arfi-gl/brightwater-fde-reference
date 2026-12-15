"""Create the schema and load Brightwater's data from the snapshot GL ships with your starter.

    python -m data.seed

Safe to re-run: it drops and recreates the public schema.
"""
import gzip
import json
from pathlib import Path

from bw import db

ROOT = Path(__file__).resolve().parent.parent
ORDER = ["staff", "donors", "portfolio_assignments", "recurring_plans", "gifts",
         "soft_credits", "contacts", "tasks", "planned_asks", "budget", "actuals", "cash_forecast",
         "children", "caregiver_notes"]


def main():
    data = json.loads(gzip.decompress((ROOT / "data" / "brightwater_seed.json.gz").read_bytes()))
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
                        cp.write_row([json.dumps(r[c]) if isinstance(r[c], (dict, list)) else r[c] for c in cols])
    print("Seeded:", {t: len(data[t]) for t in ORDER})


if __name__ == "__main__":
    main()
