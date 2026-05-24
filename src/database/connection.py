from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "db" / "dynastasie.db"
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "db" / "schema.sql"


def _run_migrations(conn: sqlite3.Connection) -> None:
    for col, coltype in [
        ("hrv", "REAL"),
        ("rhr", "REAL"),
        ("sleep_min", "REAL"),
        ("steps", "INTEGER"),
    ]:
        try:
            conn.execute(f"ALTER TABLE vigueur_entries ADD COLUMN {col} {coltype}")
        except sqlite3.OperationalError:
            pass
    try:
        conn.execute("ALTER TABLE npt_notes ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'")
    except sqlite3.OperationalError:
        pass
    # friction_score sémantique changée : 0-100 (100=parfait), + hrv_delta_s1
    try:
        conn.execute("ALTER TABLE semaines_audit ADD COLUMN hrv_delta_s1 REAL")
    except sqlite3.OperationalError:
        pass
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS npt_personnes (
            id          INTEGER PRIMARY KEY,
            prenom      TEXT    NOT NULL,
            nom         TEXT    NOT NULL DEFAULT '',
            liens       TEXT    NOT NULL DEFAULT '',
            etat        TEXT    NOT NULL DEFAULT 'En vie et proche'
                                CHECK (etat IN ('En vie et proche', 'En vie et distant', 'Mort')),
            proximite   INTEGER,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
            updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS npt_notes (
            id          INTEGER PRIMARY KEY,
            personne_id INTEGER NOT NULL REFERENCES npt_personnes(id) ON DELETE CASCADE,
            date_note   TEXT,
            contenu     TEXT    NOT NULL,
            source      TEXT    NOT NULL DEFAULT 'manual'
                                CHECK (source IN ('manual', 'notion')),
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );
        -- Migration : ajoute source si la table existait déjà sans cette colonne
        CREATE INDEX IF NOT EXISTS idx_npt_notes_personne ON npt_notes(personne_id, date_note DESC);
        CREATE TABLE IF NOT EXISTS audit_trimestriel (
            id                  INTEGER PRIMARY KEY,
            saison              TEXT    NOT NULL
                                 CHECK (saison IN ('Hiver','Printemps','Été','Automne')),
            annee               INTEGER NOT NULL,
            p1_accomplissements TEXT,
            p1_burnout          TEXT,
            p1_energie          TEXT,
            p2_direction        TEXT,
            p2_piliers          TEXT,
            p2_intentions       TEXT,
            p3_concretisation   TEXT,
            p3_frictions        TEXT,
            p3_echelle          TEXT,
            p4_solutions        TEXT,
            p4_non_negotiable   TEXT,
            created_at          TEXT    NOT NULL DEFAULT (datetime('now')),
            updated_at          TEXT    NOT NULL DEFAULT (datetime('now')),
            UNIQUE(saison, annee)
        );
        CREATE TABLE IF NOT EXISTS audit_annuel (
            id          INTEGER PRIMARY KEY,
            annee       INTEGER NOT NULL UNIQUE,
            date_audit  TEXT,
            theme1      TEXT,
            theme2      TEXT,
            theme3      TEXT,
            theme4      TEXT,
            conclusion  TEXT,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
            updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        );
    """)


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        with open(SCHEMA_PATH, encoding="utf-8") as f:
            conn.executescript(f.read())
        _run_migrations(conn)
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
