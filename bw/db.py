"""Tiny Postgres helper. Works against local Postgres or a Supabase connection string."""
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from bw.config import DATABASE_URL


@contextmanager
def connect(url: str | None = None):
    conn = psycopg.connect(url or DATABASE_URL, row_factory=dict_row, autocommit=True)
    try:
        yield conn
    finally:
        conn.close()


def query(sql: str, params=None, url: str | None = None) -> list[dict]:
    with connect(url) as conn:
        cur = conn.execute(sql, params or ())
        return cur.fetchall() if cur.description else []


def one(sql: str, params=None, url: str | None = None) -> dict | None:
    rows = query(sql, params, url)
    return rows[0] if rows else None


def execute(sql: str, params=None, url: str | None = None) -> None:
    with connect(url) as conn:
        conn.execute(sql, params or ())
