"""
Script de premier lancement Powens.

Usage :
    python3 scripts/powens_setup.py            # vérifie le token + sync
    python3 scripts/powens_setup.py --store    # stocke aussi le token dans powens_credentials
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from dotenv import load_dotenv

load_dotenv(ROOT_DIR / ".env")

from src.collectors.powens_collector import PowensSyncService
from src.database.connection import db_session, init_db

_SEP = "─" * 56
_OK = "✓"
_KO = "✗"
_WARN = "⚠"


def _print_status(status: dict) -> None:
    print(f"\n{_SEP}")
    print("  ÉTAT DES CONNEXIONS POWENS")
    print(_SEP)
    if "error" in status:
        print(f"  {_KO}  Erreur : {status['error']}")
        return
    for source, info in status.items():
        icon = _OK if info["ok"] else _KO
        last = info["last_update"] or "jamais"
        state = info["state"] or "OK"
        print(f"  {icon}  {source:<12} | state={state:<20} | last_update={last}")
    print(_SEP)


def _print_summary(summary: dict) -> None:
    print(f"\n{_SEP}")
    print("  RÉSULTAT DE LA SYNCHRONISATION")
    print(_SEP)
    print(f"  Date          : {summary['date_sync']}")
    print(f"  Comptes       : {summary['comptes_syncés']}")
    print(f"  Transactions  : {summary['transactions_ajoutées']} ajoutées")
    print(f"  Positions     : {summary['positions_syncées']}")
    print(f"  Net Worth     : {summary.get('net_worth', 0):,.2f} €")
    if summary["erreurs"]:
        print(f"\n  {_WARN} Erreurs partielles :")
        for e in summary["erreurs"]:
            print(f"      - {e}")
    else:
        print(f"\n  {_OK}  Sync complète sans erreur.")
    print(_SEP)


def _store_token(token: str, status: dict) -> None:
    conn_ids = [info["conn_id"] for info in status.values() if "conn_id" in info]
    with db_session() as conn:
        existing = conn.execute("SELECT id FROM powens_credentials LIMIT 1").fetchone()
        if existing:
            conn.execute(
                """UPDATE powens_credentials
                   SET access_token=?, connection_ids=?, updated_at=datetime('now')""",
                (token, json.dumps(conn_ids)),
            )
        else:
            conn.execute(
                """INSERT INTO powens_credentials (access_token, connection_ids)
                   VALUES (?, ?)""",
                (token, json.dumps(conn_ids)),
            )
    print(f"  {_OK}  Token stocké dans powens_credentials (connection_ids={conn_ids})")


def main() -> int:
    parser = argparse.ArgumentParser(description="Setup et vérification Powens.")
    parser.add_argument(
        "--store", action="store_true", help="Stocke le token dans powens_credentials (SQLite)"
    )
    parser.add_argument(
        "--sync-only",
        action="store_true",
        help="Lance uniquement la sync sans vérification préalable",
    )
    args = parser.parse_args()

    token = os.getenv("POWENS_ACCESS_TOKEN", "")
    if not token:
        print(f"{_KO}  POWENS_ACCESS_TOKEN absent du .env — abandon.")
        return 1

    print("\n  DynaStasie — Powens Setup")
    print(f"  Base URL : {os.getenv('POWENS_BASE_URL', '?')}")
    print(f"  Token    : {token[:20]}…")

    # Init DB si nécessaire
    init_db()

    svc = PowensSyncService(token)

    if not args.sync_only:
        print("\n  → Vérification des connexions…")
        status = svc.check_status()
        _print_status(status)

        if "error" in status:
            return 1

        if args.store:
            _store_token(token, status)
    else:
        status = {}

    print("\n  → Lancement de la synchronisation…")
    summary = svc.sync_all()
    _print_summary(summary)

    return 0 if not summary["erreurs"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
