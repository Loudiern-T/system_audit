from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.collectors.screen_time_client import get_screen_time_summary
from src.collectors.notion_api import upsert_screen_time


def run(
    host: str | None = None,
    top_n: int = 5,
    push_to_notion: bool = True,
) -> dict:
    """
    Fetch Samsung screen time via ADB, merge into the persistent store,
    and (unless push_to_notion=False) update the weekly Notion page.
    """
    summary = get_screen_time_summary(host=host, top_n=top_n)
    total = summary["total_screen_time_minutes"]
    top_apps = summary["top_apps"]
    added = summary["new_sessions_added"]

    print(
        f"Temps d'écran semaine : {total} min ({round(total / 60, 1)} h) "
        f"— {added} nouvelles sessions ajoutées au store."
    )
    for app in top_apps:
        print(f"  {app['name']:<30} {app['foreground_minutes']} min")

    notion_page = None
    if push_to_notion:
        top_apps_text = ", ".join(
            f"{app['name']} ({app['foreground_minutes']}min)" for app in top_apps
        )
        metrics = {
            "screen_time_minutes": total,
            "top_apps_text": top_apps_text,
        }
        print(json.dumps({"screen_time": metrics}, indent=2, ensure_ascii=True))
        try:
            notion_page = upsert_screen_time(metrics)
            print("Notion : métriques temps d'écran poussées avec succès.")
        except Exception as exc:
            print(f"Notion : échec — {exc}")

    return {"summary": summary, "notion_page": notion_page}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Récupère les stats Samsung via ADB WiFi, stocke, et pousse vers Notion."
    )
    parser.add_argument(
        "--host",
        default=None,
        help="IP du Samsung (ex: 192.168.1.42). Remplace SAMSUNG_ADB_HOST dans .env.",
    )
    parser.add_argument("--top-n", type=int, default=5, help="Nombre d'apps à lister.")
    parser.add_argument(
        "--fetch-only",
        action="store_true",
        help="Récupère et stocke les sessions sans pousser vers Notion.",
    )
    parser.add_argument(
        "--no-notion",
        action="store_true",
        help="Alias de --fetch-only.",
    )
    args = parser.parse_args()
    push = not (args.fetch_only or args.no_notion)
    run(host=args.host, top_n=args.top_n, push_to_notion=push)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
