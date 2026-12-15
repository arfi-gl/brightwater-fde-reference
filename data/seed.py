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


def write_photos(kids, planted):
    """Synthetic cartoon 'photos', one per caregiver note, as a caregiver's phone would save them:
    JPEGs with GPS coordinates in the EXIF data. Some also show other children in the background
    (answer key: planted_problems.json). Seeding rewrites them byte for byte; they are committed so hosted apps have them."""
    from PIL import Image, ImageDraw

    out = ROOT / "data" / "photos"
    out.mkdir(parents=True, exist_ok=True)
    others = set(planted["photos_with_other_children"])
    shirts = [(244, 162, 97), (42, 157, 143), (233, 196, 106), (138, 177, 125), (231, 111, 81), (144, 168, 195)]

    def child(d, cx, cy, size, shirt):
        r = size // 2
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(123, 82, 52))                       # face
        d.ellipse([cx - r // 2 - 4, cy - r // 4 - 4, cx - r // 2 + 4, cy - r // 4 + 4], fill="black")
        d.ellipse([cx + r // 2 - 4, cy - r // 4 - 4, cx + r // 2 + 4, cy - r // 4 + 4], fill="black")
        d.arc([cx - r // 2, cy, cx + r // 2, cy + r // 2], 0, 180, fill="black", width=3)   # smile
        d.rounded_rectangle([cx - r, cy + r, cx + r, cy + 3 * r], radius=r // 2, fill=shirt)  # body

    for i, k in enumerate(kids):
        for j in (1, 2):
            path = f"data/photos/{k['id']}_{j}.jpg"
            img = Image.new("RGB", (480, 360), (253, 246, 236))
            d = ImageDraw.Draw(img)
            d.rectangle([0, 260, 480, 360], fill=(203, 184, 157))
            if path in others:
                for n, cx in enumerate((70, 410)[: 1 + (i + j) % 2]):
                    child(d, cx, 150, 50, shirts[(i + j + n + 2) % len(shirts)])
            child(d, 240, 110, 90, shirts[(i + j) % len(shirts)])
            d.text((10, 340), f"SYNTHETIC {k['id']}-{j}", fill=(90, 90, 90))
            exif = Image.Exif()
            exif[0x010F], exif[0x0110], exif[0x0132] = "PhoneCo", "Caregiver phone", "2026:11:15 10:30:00"
            gps = exif.get_ifd(0x8825)   # GPS IFD: a point near Mbabane, Eswatini
            gps.update({1: "S", 2: (26.0, 19.0, 12.0 + i), 3: "E", 4: (31.0, 8.0, 30.0 + j)})
            img.save(ROOT / path, "JPEG", quality=80, exif=exif)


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
    write_photos(data["children"], G.PLANTED)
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
