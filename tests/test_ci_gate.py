"""Week 7: the pipeline deploys only after the tests pass, and only from main."""
from pathlib import Path

import yaml

CI = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "ci.yml"


def _ci():
    assert CI.exists(), "no .github/workflows/ci.yml"
    return yaml.safe_load(CI.read_text())


def _runs(job) -> str:
    return "\n".join(s.get("run", "") for s in job.get("steps", []))


def test_a_job_runs_the_test_suite():
    jobs = _ci()["jobs"]
    assert any("pytest" in _runs(j) for j in jobs.values())


def test_deploy_waits_for_tests_and_only_runs_on_main():
    jobs = _ci()["jobs"]
    test_jobs = {name for name, j in jobs.items() if "pytest" in _runs(j)}
    deploys = [j for j in jobs.values() if "deploy" in str(j.get("steps", "")).lower() and "pytest" not in _runs(j)]
    assert deploys, "no deploy job"
    for d in deploys:
        needs = d.get("needs", [])
        needs = [needs] if isinstance(needs, str) else needs
        assert test_jobs & set(needs), "deploy job does not depend on the test job"
        cond = d.get("if", "")
        assert "refs/heads/main" in cond and "push" in cond, "deploy must run only on pushes to main"


def test_deploy_is_smoke_tested():
    jobs = _ci()["jobs"]
    deploy_steps = " ".join(_runs(j) for j in jobs.values() if "pytest" not in _runs(j))
    assert "/health" in deploy_steps, "no smoke test against /health after deploy"
