"""Learner starters build cleanly, hold no answer keys, and leave the week's work as stubs."""
import ast
import compileall

import pytest

from starters.make_starter import build
from starters.manifest import WEEKS


@pytest.mark.parametrize("week", sorted(WEEKS))
def test_starter_builds_without_answer_keys(week, tmp_path):
    out = build(week, tmp_path / f"w{week}")
    assert compileall.compile_dir(out, quiet=1)
    assert not list(out.rglob("instructor*")), "answer keys leaked into the starter"
    assert not list(out.rglob("planted_problems.json"))
    assert not (out / "data" / "generate.py").exists(), "the generator names every planted problem"
    assert "!!!" not in "".join(p.read_text() for p in out.rglob("*.py"))
    assert (out / "MILESTONE.md").exists()
    for path, funcs in WEEKS[week].get("stubs", {}).items():
        tree = ast.parse((out / path).read_text())
        bodies = {n.name: ast.unparse(n) for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for f in funcs:
            assert f"TODO (Week {week})" in bodies[f], f"{path}:{f} is not stubbed"


def test_later_weeks_are_not_in_earlier_starters(tmp_path):
    out = build(2, tmp_path / "w2")
    assert not (out / "week06_board_agent").exists() and not (out / "week09_child_updates").exists()


def test_checks_can_be_held_back(tmp_path):
    out = build(6, tmp_path / "w6", with_checks=False)
    assert not (out / "checks").exists()
    assert "released after you submit your diagnosis" in (out / "MILESTONE.md").read_text()
