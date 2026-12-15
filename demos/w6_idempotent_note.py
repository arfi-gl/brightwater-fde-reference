"""Week 6 demo D2: a retry that creates a duplicate, and the idempotency-key fix.

    python -m demos.w6_idempotent_note

Uses a demo table of its own (demo_notes), not the contractor's server or the pledges data.
"""
import uuid

from bw import db


def setup():
    db.execute("""create table if not exists demo_notes (id text primary key, donor_id text, note text,
                  idempotency_key text unique, created_at timestamptz default now())""")
    db.execute("delete from demo_notes")


def log_note_naive(donor_id: str, note: str) -> str:
    """Every call inserts a row, so a client retry after a timeout writes the note twice."""
    nid = uuid.uuid4().hex[:8]
    db.execute("insert into demo_notes (id, donor_id, note) values (%s,%s,%s)", (nid, donor_id, note))
    return nid


def log_note_safe(donor_id: str, note: str, idempotency_key: str) -> str:
    """The caller sends the same key on a retry; the second call returns the first row instead of a new one."""
    db.execute("""insert into demo_notes (id, donor_id, note, idempotency_key) values (%s,%s,%s,%s)
                  on conflict (idempotency_key) do nothing""", (uuid.uuid4().hex[:8], donor_id, note, idempotency_key))
    return db.one("select id from demo_notes where idempotency_key=%s", (idempotency_key,))["id"]


def count() -> int:
    return db.one("select count(*) n from demo_notes")["n"]


def main():
    setup()
    log_note_naive("d0001", "Called, left a message")
    log_note_naive("d0001", "Called, left a message")          # the client retried
    naive = count()
    setup()
    key = "call-d0001-2026-12-14"
    a = log_note_safe("d0001", "Called, left a message", key)
    b = log_note_safe("d0001", "Called, left a message", key)  # the client retried with the same key
    print(f"naive: {naive} rows after a retry; with an idempotency key: {count()} row (same id: {a == b})")
    db.execute("drop table demo_notes")
    return naive, a == b


if __name__ == "__main__":
    main()
