"""Client for the mock DonorBase/Ledger API (mock_api/app.py).

Set LEDGER_API_URL to call a deployed mock API; otherwise calls go to the app in-process,
so tests and local runs need nothing else running. Faults configured on the mock API
(MOCK_FAULTS / MOCK_FAULT_SCHEDULE) reach every caller either way.
"""
import os
import time

import logging

import httpx

API_KEY = os.getenv("MOCK_API_KEY", "dev-key")
for _name in ("httpx", "httpx2"):
    logging.getLogger(_name).setLevel(logging.WARNING)
_client = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        url = os.getenv("LEDGER_API_URL")
        if url:
            _client = httpx.Client(base_url=url, timeout=10, headers={"x-api-key": API_KEY})
        else:
            from fastapi.testclient import TestClient
            from mock_api.app import app
            _client = TestClient(app, headers={"x-api-key": API_KEY})
    return _client


def request(method: str, path: str, *, retries: int = 0, **kwargs):
    """Retries only 5xx and network errors, with backoff. The caller decides how many."""
    for attempt in range(retries + 1):
        try:
            r = client().request(method, path, **kwargs)
            if r.status_code < 500:
                break
        except httpx.TransportError:
            if attempt == retries:
                raise
        if attempt < retries:
            time.sleep(0.2 * 2 ** attempt)
    r.raise_for_status()
    return r.json()


def get(path: str, retries: int = 0, **params):
    return request("GET", path, retries=retries, params={k: v for k, v in params.items() if v is not None})
