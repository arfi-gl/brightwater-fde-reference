"""Prove each starter is real work: its self-check fails on the starter and passes on the reference.

    python -m starters.verify            # all weeks
    python -m starters.verify --week 2

Needs DATABASE_URL (each run reseeds it). Week 1 has nothing stubbed, so its check must pass.
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from starters.make_starter import build
from starters.manifest import WEEKS

ROOT = Path(__file__).resolve().parent.parent


def _pytest(cwd: Path, targets: list[str]) -> int:
    env = {**os.environ, "LLM_MODE": "offline", "PYTHONPATH": str(cwd)}
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *targets],
                          cwd=cwd, env=env, capture_output=True, text=True).returncode


def verify(week: int) -> bool:
    spec = WEEKS[week]
    ref = _pytest(ROOT, spec["checks"])
    with tempfile.TemporaryDirectory() as tmp:
        out = build(week, Path(tmp) / f"week{week:02d}")
        targets = ["checks/" + Path(c.split("::")[0]).name + ("::" + c.split("::")[1] if "::" in c else "")
                   for c in spec["checks"]]
        starter = _pytest(out, targets)
    stubbed = bool(spec.get("stubs") or spec.get("blank") or spec.get("templates") or spec.get("copy_as"))
    ok = ref == 0 and ((starter != 0) if stubbed else (starter == 0))
    print(f"week {week}: reference {'passes' if ref == 0 else 'FAILS'}, starter "
          f"{'fails' if starter else 'passes'} -> {'ok' if ok else 'PROBLEM'}")
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", type=int, choices=sorted(WEEKS))
    a = ap.parse_args()
    weeks = [a.week] if a.week else sorted(WEEKS)
    sys.exit(0 if all([verify(w) for w in weeks]) else 1)
