#!/usr/bin/env python3
"""
Seed sequences_mode depuis le BLUEPRINT DynaStasie (26 séquences 2025-2028).
Idempotent — ne recrée pas les séquences existantes.
Recalcule ensuite mode_actif sur toutes les semaines_audit existantes.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.database.connection import db_session, init_db

SEQUENCES = [
    (1,  "UTC",        "2025-08-26", "2025-10-12"),
    (2,  "Entreprise", "2025-10-13", "2025-11-16"),
    (3,  "UTC",        "2025-11-17", "2025-12-21"),
    (4,  "Entreprise", "2025-12-22", "2026-01-04"),
    (5,  "UTC",        "2026-01-05", "2026-01-18"),
    (6,  "Entreprise", "2026-01-19", "2026-02-22"),
    (7,  "UTC",        "2026-02-23", "2026-04-05"),
    (8,  "Entreprise", "2026-04-06", "2026-05-17"),
    (9,  "UTC",        "2026-05-18", "2026-06-30"),
    (10, "Entreprise", "2026-07-01", "2026-08-30"),
    (11, "UTC",        "2026-08-31", "2026-10-11"),
    (12, "Entreprise", "2026-10-12", "2026-11-15"),
    (13, "UTC",        "2026-11-16", "2026-12-22"),
    (14, "Entreprise", "2026-12-23", "2027-01-03"),
    (15, "UTC",        "2027-01-04", "2027-01-17"),
    (16, "Entreprise", "2027-01-18", "2027-02-21"),
    (17, "UTC",        "2027-02-22", "2027-04-04"),
    (18, "Entreprise", "2027-04-05", "2027-05-09"),
    (19, "UTC",        "2027-05-10", "2027-06-27"),
    (20, "Entreprise", "2027-06-28", "2027-08-29"),
    (21, "UTC",        "2027-08-30", "2027-10-10"),
    (22, "Entreprise", "2027-10-11", "2027-11-14"),
    (23, "UTC",        "2027-11-15", "2027-12-19"),
    (24, "Entreprise", "2027-12-20", "2028-01-02"),
    (25, "UTC",        "2028-01-03", "2028-01-16"),
    (26, "Entreprise", "2028-01-17", "2028-08-25"),
]


def seed() -> None:
    init_db()
    inserted = 0

    with db_session() as conn:
        for numero, lieu, debut, fin in SEQUENCES:
            existing = conn.execute(
                "SELECT id FROM sequences_mode WHERE numero = ?", (numero,)
            ).fetchone()
            if existing:
                continue
            conn.execute(
                "INSERT INTO sequences_mode (numero, lieu, date_debut, date_fin) VALUES (?, ?, ?, ?)",
                (numero, lieu, debut, fin),
            )
            inserted += 1

    print(f"[sequences_mode] {inserted} séquences insérées ({len(SEQUENCES) - inserted} déjà présentes).")


def update_mode_actif() -> None:
    """Recalcule mode_actif sur toutes les semaines_audit depuis sequences_mode."""
    with db_session() as conn:
        weeks = conn.execute("SELECT id, week_start FROM semaines_audit").fetchall()
        updated = 0
        for w in weeks:
            row = conn.execute(
                """SELECT lieu FROM sequences_mode
                   WHERE ? BETWEEN date_debut AND date_fin""",
                (w["week_start"],),
            ).fetchone()
            mode = row["lieu"] if row else "UTC"
            conn.execute(
                "UPDATE semaines_audit SET mode_actif = ? WHERE id = ?",
                (mode, w["id"]),
            )
            updated += 1
        print(f"[semaines_audit] mode_actif recalculé pour {updated} semaines.")

    # Vérification de la semaine courante (2026-05-18 → doit être UTC séquence 9)
    with db_session() as conn:
        check = conn.execute(
            "SELECT week_start, mode_actif FROM semaines_audit WHERE week_start = '2026-05-18'"
        ).fetchone()
        if check:
            print(f"[check] S21 2026-05-18 → mode_actif = {check['mode_actif']} (attendu: UTC)")


if __name__ == "__main__":
    seed()
    update_mode_actif()
    print("Done. Vérification : python3 -c \"import sqlite3; c=sqlite3.connect('db/dynastasie.db'); print(c.execute('SELECT * FROM sequences_mode').fetchall())\"")
