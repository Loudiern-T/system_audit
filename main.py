"""
DynaStasie OS — Orchestrateur CLI

Commandes :
  vigueur      Sync Intervals.icu → Notion + SQLite
  logos        Sync temps écran Samsung ADB → Notion + SQLite
  init-db      Initialise la base de données SQLite
  app          Lance l'interface Streamlit (défaut)
"""
from __future__ import annotations

import sys


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "app"

    if cmd == "vigueur":
        from bots.vigueur_bot import main as _m
        return _m()

    if cmd == "logos":
        from bots.logos_bot import main as _m
        return _m()

    if cmd == "init-db":
        from src.database.connection import init_db
        init_db()
        return 0

    if cmd == "app":
        import os
        import subprocess
        from pathlib import Path
        root = Path(__file__).resolve().parent
        return subprocess.call(
            ["streamlit", "run", str(root / "src" / "app" / "ui_main.py")],
            cwd=str(root),
            env={**os.environ, "PYTHONPATH": str(root)},
        )

    print(f"Commande inconnue : {cmd}\nUsage: python main.py [vigueur|logos|init-db|app]")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
