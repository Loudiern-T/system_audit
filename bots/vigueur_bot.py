from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.collectors.intervals_client import IntervalsAPIError, IntervalsClient
from src.collectors.notion_api import NotionAPIError, upsert_vigueur
from src.database.connection import db_session

_UPSERT_WELLNESS = """
INSERT INTO vigueur_entries
    (date_entry, ctl, atl, tsb, vo2max, hrv, rhr, sleep_min, steps, source, fetched_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'intervals.icu', datetime('now'))
ON CONFLICT(date_entry) DO UPDATE SET
    ctl=COALESCE(excluded.ctl, ctl),
    atl=COALESCE(excluded.atl, atl),
    tsb=COALESCE(excluded.tsb, tsb),
    vo2max=COALESCE(excluded.vo2max, vo2max),
    hrv=COALESCE(excluded.hrv, hrv),
    rhr=COALESCE(excluded.rhr, rhr),
    sleep_min=COALESCE(excluded.sleep_min, sleep_min),
    steps=COALESCE(excluded.steps, steps),
    fetched_at=excluded.fetched_at
"""

_UPSERT_ACTIVITIES = """
INSERT INTO vigueur_entries
    (date_entry, tss, distance_km, moving_time_min, source, fetched_at)
VALUES (?, ?, ?, ?, 'intervals.icu', datetime('now'))
ON CONFLICT(date_entry) DO UPDATE SET
    tss=excluded.tss,
    distance_km=excluded.distance_km,
    moving_time_min=excluded.moving_time_min,
    fetched_at=excluded.fetched_at
"""


def _wellness_to_row(entry: dict) -> tuple:
    def _f(v):
        return round(float(v), 2) if v is not None else None

    ctl = _f(entry.get("ctl"))
    atl = _f(entry.get("atl"))
    # Intervals.icu affiche Form = round(CTL) - round(ATL) — on reproduit ce calcul
    tsb = (
        (round(entry["ctl"]) - round(entry["atl"])) if ctl is not None and atl is not None else None
    )

    sleep_secs = entry.get("sleepSecs")
    steps_raw = entry.get("steps")
    return (
        entry.get("id"),
        ctl,
        atl,
        tsb,
        _f(entry.get("vo2max")),
        _f(entry.get("hrv")),
        _f(entry.get("restingHR")),
        round(float(sleep_secs) / 60, 1) if sleep_secs else None,
        int(steps_raw) if steps_raw is not None else None,
    )


def _aggregate_activities(activities: list[dict]) -> dict[str, tuple]:
    """Group activities by date, sum TSS / distance / moving_time."""
    daily: dict[str, dict] = {}
    for act in activities:
        date = (act.get("start_date_local") or "")[:10]
        if not date:
            continue
        d = daily.setdefault(date, {"tss": 0.0, "dist_m": 0.0, "time_s": 0.0})
        d["tss"] += act.get("icu_training_load") or 0
        d["dist_m"] += act.get("distance") or 0
        d["time_s"] += act.get("moving_time") or 0

    result = {}
    for date, vals in daily.items():
        result[date] = (
            date,
            round(vals["tss"], 1) if vals["tss"] else None,
            round(vals["dist_m"] / 1000, 2) if vals["dist_m"] else None,
            round(vals["time_s"] / 60, 1) if vals["time_s"] else None,
        )
    return result


def run(push_to_notion: bool = True, lookback_days: int = 180) -> dict:
    client = IntervalsClient()

    # ── 1. Wellness → CTL / ATL / TSB / HRV / RHR / Sleep ────────
    entries = client.get_wellness(lookback_days=lookback_days)
    wellness_rows = [_wellness_to_row(e) for e in entries if e.get("id")]

    with db_session() as conn:
        conn.executemany(_UPSERT_WELLNESS, wellness_rows)
    print(f"[DB] {len(wellness_rows)} entrées wellness insérées/mises à jour.")

    # ── 2. Activities → TSS / Distance / Durée ───────────────────
    try:
        activities = client.get_activities(lookback_days=lookback_days)
        act_rows = list(_aggregate_activities(activities).values())
        with db_session() as conn:
            conn.executemany(_UPSERT_ACTIVITIES, act_rows)
        print(
            f"[DB] {len(act_rows)} jours d'activités insérés/mis à jour ({len(activities)} activités)."
        )
    except IntervalsAPIError as exc:
        print(f"[WARN] Activities sync échoué : {exc}")

    # ── 3. Latest metrics → Notion ───────────────────────────────
    metrics = client.get_latest_metrics()
    print(f"Intervals.icu — source date : {metrics.get('source_date')}")
    print(
        json.dumps(
            {k: v for k, v in metrics.items() if k != "source_date"},
            indent=2,
            ensure_ascii=True,
        )
    )

    notion_page = None
    if push_to_notion:
        try:
            notion_page = upsert_vigueur(metrics)
            print("Notion : métriques vigueur publiées.")
        except NotionAPIError as exc:
            print(f"Notion : échec — {exc}")

    return {"metrics": metrics, "notion_page": notion_page, "synced_rows": len(wellness_rows)}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sync Intervals.icu (wellness + activities) → SQLite + Notion."
    )
    parser.add_argument("--no-notion", action="store_true")
    parser.add_argument(
        "--lookback",
        type=int,
        default=180,
        help="Jours d'historique à synchroniser (défaut : 180).",
    )
    args = parser.parse_args()

    try:
        run(push_to_notion=not args.no_notion, lookback_days=args.lookback)
    except IntervalsAPIError as exc:
        print(f"Erreur Intervals.icu : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
