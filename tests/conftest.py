"""Tests run against a real Postgres (CI starts one as a service) in offline LLM mode.

The database named in DATABASE_URL is wiped and re-seeded once per test session.
"""
import os

os.environ.setdefault("LLM_MODE", "offline")
os.environ["LLM_MODE"] = "offline"   # never spend money in tests

import pytest  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    from data import seed
    seed.main()
    yield


@pytest.fixture()
def fresh_db():
    """For tests that write: reseed afterwards so other tests see the original data."""
    yield
    from data import seed
    seed.main()
