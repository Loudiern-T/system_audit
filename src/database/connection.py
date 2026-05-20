from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "db" / "dynastasie.db"
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "db" / "schema.sql"


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        with open(SCHEMA_PATH, encoding="utf-8") as f:
            conn.executescript(f.read())
    print(f"[DB] Initialisé : {DB_PATH}")


@contextmanager
def db_session():
    """Context manager transactionnel. Commite on exit, rollback on exception."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
