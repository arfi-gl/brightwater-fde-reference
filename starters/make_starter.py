"""Build one week's learner starter from the reference build.

    python -m starters.make_starter --week 2 --out ../brightwater-week02-starter
    python -m starters.make_starter --week 6 --out /tmp/w6 --no-checks   # checks released after diagnosis

The output is a plain folder: GL pushes it to the learner template repo (or a start/weekNN branch).
"""
import argparse
import ast
import gzip
import json
import shutil
from pathlib import Path

from starters.manifest import COMMON, WEEKS

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = Path(__file__).resolve().parent / "templates"
NEVER = {"instructor", "__pycache__", ".pytest_cache", "traces", "cleared", "csv"}


def _snapshot_data(out: Path):
    """Learners get the data, not the generator: generate.py names every planted problem."""
    from data import generate as G
    (out / "data" / "generate.py").unlink(missing_ok=True)
    shutil.copy2(TEMPLATES / "seed_from_snapshot.py", out / "data" / "seed.py")
    blob = json.dumps(G.build(), default=str).encode()
    (out / "data" / "brightwater_seed.json.gz").write_bytes(gzip.compress(blob, mtime=0))


def _strip_teaching_notes(out: Path):
    """Inherited systems should look like what a client hands over: drop the '!!!' notes for GL staff."""
    for p in out.rglob("*.py"):
        text = p.read_text()
        if "!!!" in text:
            p.write_text("".join(l for l in text.splitlines(keepends=True) if not l.lstrip().startswith("!!!")))


def _copy(src: Path, dst: Path):
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*NEVER, "*.pyc"))
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def stub_functions(source: str, stubs: dict[str, str], week: int) -> str:
    """Replace each named function's body (keeping its docstring) with a NotImplementedError."""
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in stubs \
                and node.name not in found:
            found[node.name] = node
    missing = set(stubs) - set(found)
    if missing:
        raise KeyError(f"functions not found: {sorted(missing)}")
    # edit from the bottom so earlier line numbers stay valid
    for name, node in sorted(found.items(), key=lambda kv: -kv[1].lineno):
        body = node.body
        first = body[0]
        has_doc = isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) \
            and isinstance(first.value.value, str)
        if has_doc:
            start = body[1].lineno if len(body) > 1 else None
        else:
            start = first.lineno
        indent = " " * first.col_offset
        stub = f'{indent}raise NotImplementedError("TODO (Week {week}): {stubs[name]}")\n'
        if start is None:       # docstring only
            lines.insert(node.end_lineno, stub)
            continue
        lines[start - 1:node.end_lineno] = [stub]
    return "".join(lines)


def blank_constants(source: str, blanks: dict[str, str], week: int) -> str:
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    targets = [n for n in tree.body if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id in blanks for t in n.targets)]
    if len(targets) != len(blanks):
        raise KeyError(f"constants not found: {sorted(blanks)}")
    for node in sorted(targets, key=lambda n: -n.lineno):
        name = node.targets[0].id
        lines[node.lineno - 1:node.end_lineno] = [f'{name} = """TODO (Week {week}): {blanks[name]}."""\n']
    return "".join(lines)


def build(week: int, out: Path, with_checks: bool = True) -> Path:
    spec = WEEKS[week]
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for rel in [*COMMON, *spec["include"]]:
        src = ROOT / rel
        if src.exists():
            _copy(src, out / rel)
    _snapshot_data(out)
    for rel in spec.get("exclude", []):
        (out / rel).unlink(missing_ok=True)
    for dst, src in spec.get("copy_as", {}).items():
        text = (ROOT / src).read_text()
        header = (f'"""Week {week}: your fixed server goes here. It starts as an exact copy of {Path(src).name}.\n'
                  f'Keep the tool names the board view uses; change everything else you need to."""\n')
        (out / dst).write_text(header + text)
    _strip_teaching_notes(out)
    for path, stubs in spec.get("stubs", {}).items():
        p = out / path
        p.write_text(stub_functions(p.read_text(), stubs, week))
    for path, blanks in spec.get("blank", {}).items():
        p = out / path
        p.write_text(blank_constants(p.read_text(), blanks, week))
    for dst, name in spec.get("templates", {}).items():
        (out / dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(TEMPLATES / name, out / dst)
    tests = out / "tests"
    tests.mkdir(exist_ok=True)
    for name in ("__init__.py", "conftest.py"):
        shutil.copy2(ROOT / "tests" / name, tests / name)
    if with_checks:
        checks = out / "checks"
        checks.mkdir(exist_ok=True)
        (checks / "__init__.py").write_text("")
        shutil.copy2(ROOT / "tests" / "conftest.py", checks / "conftest.py")
        for item in spec["checks"]:
            f = item.split("::")[0]
            shutil.copy2(ROOT / f, checks / Path(f).name)
    (out / "MILESTONE.md").write_text(_milestone(week, spec, with_checks))
    return out


def _milestone(week: int, spec: dict, with_checks: bool) -> str:
    stubbed = [f"- `{p}`: {', '.join(f'`{n}`' for n in s)}" for p, s in spec.get("stubs", {}).items()]
    stubbed += [f"- `{p}`: {', '.join(f'`{n}`' for n in s)}" for p, s in spec.get("blank", {}).items()]
    stubbed += [f"- `{p}` (starts from a GL template)" for p in spec.get("templates", {})]
    check_line = ("Run `pytest checks -q`. The checks test what your code does; they do not show how to do it."
                  if with_checks else
                  "Your self-check is released after you submit your diagnosis, because the checks name what "
                  "is wrong.")
    return (f"# Week {week}: {spec['title']}\n\n{spec['brief']}\n\n## What you build\n\n"
            + ("\n".join(stubbed) if stubbed else "- Nothing is stubbed this week: the work is using, reading "
               "and assessing what is here.")
            + f"\n\nEvery stub raises `NotImplementedError(\"TODO (Week {week}): ...\")` until you replace it.\n\n"
            f"## Check your work\n\n{check_line}\n\nSetup is the same as in pre-work: `pip install -r "
            f"requirements.txt`, set `DATABASE_URL`, run `python -m data.seed`.\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", type=int, required=True, choices=sorted(WEEKS))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--no-checks", action="store_true", help="leave the self-check out (released later)")
    a = ap.parse_args()
    print(build(a.week, a.out, with_checks=not a.no_checks))
