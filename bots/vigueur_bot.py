from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.collectors.intervals_client import IntervalsClient, IntervalsAPIError
from src.collectors.notion_api import upsert_vigueur, NotionAPIError


def run(push_to_notion: bool = True) -> dict:
    client = IntervalsClient()
    metrics = client.get_latest_metrics()

    print(f"Intervals.icu — source date : {metrics.get('source_date')}")
    print(json.dumps(
        {k: v for k, v in metrics.items() if k != "source_date"},
        indent=2,
        ensure_ascii=True,
    ))

    notion_page = None
    if push_to_notion:
        try:
            notion_page = upsert_vigueur(metrics)
            print("Notion : métriques vigueur publiées.")
        except NotionAPIError as exc:
            print(f"Notion : échec de la publication — {exc}")

    return {"metrics": metrics, "notion_page": notion_page}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Collecte CTL/ATL/TSB/VO2max depuis Intervals.icu et publie dans Notion."
    )
    parser.add_argument(
        "--no-notion",
        action="store_true",
        help="Affiche les métriques sans les pousser dans Notion.",
    )
    args = parser.parse_args()

    try:
        run(push_to_notion=not args.no_notion)
    except IntervalsAPIError as exc:
        print(f"Erreur Intervals.icu : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
