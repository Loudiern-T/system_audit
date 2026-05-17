from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from core.strava_client import StravaClient
from core.fitness_math import (
	AthleteProfile,
	compute_daily_load,
	enrich_activities_with_tss,
	estimate_vo2max,
	load_last_fitness_state,
	save_activities_csv,
	save_fitness_history,
	save_summary,
)
from core.notion_api import upsert_vigueur


def run(
	days: int = 90,
	per_page: int = 100,
	output_path: Path | None = None,
	parsed_output_path: Path | None = None,
	history_output_path: Path | None = None,
	summary_output_path: Path | None = None,
	threshold_heart_rate: float | None = None,
	max_heart_rate: float = 200.0,
	resting_heart_rate: float = 46.0,
	push_to_notion: bool = True,
) -> dict:
	client = StravaClient()
	athlete_profile = AthleteProfile(
		max_heart_rate=max_heart_rate,
		resting_heart_rate=resting_heart_rate,
		threshold_heart_rate=threshold_heart_rate,
	)
	activities = client.get_recent_activities(days=days, per_page=per_page)
	raw_output_path = client.save_activities_backup(activities, output_path=output_path)
	parsed_activities = client.parse_activities(activities)
	enriched_activities, active_threshold = enrich_activities_with_tss(
		parsed_activities,
		threshold_heart_rate=threshold_heart_rate,
		athlete_profile=athlete_profile,
	)
	parsed_output = save_activities_csv(enriched_activities, output_path=parsed_output_path)
	initial_ctl, initial_atl = load_last_fitness_state(history_output_path)
	load_history = compute_daily_load(
		enriched_activities,
		initial_ctl=initial_ctl,
		initial_atl=initial_atl,
	)
	history_output = save_fitness_history(load_history, output_path=history_output_path)
	vo2max_summary = estimate_vo2max(
		enriched_activities,
		active_threshold,
		athlete_profile=athlete_profile,
	)
	latest_load = load_history[-1] if load_history else None
	summary = {
		"generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
		"activity_count": len(enriched_activities),
		"athlete_profile": {
			"max_heart_rate": athlete_profile.max_heart_rate,
			"resting_heart_rate": athlete_profile.resting_heart_rate,
			"threshold_heart_rate": active_threshold,
		},
		"threshold_heart_rate": active_threshold,
		"latest_load": latest_load,
		"vo2max": vo2max_summary,
	}
	summary_output = save_summary(summary, output_path=summary_output_path)
	print(f"Retrieved {len(activities)} Strava activities.")
	print(f"Saved raw activities to {raw_output_path}")
	print(f"Saved parsed activities to {parsed_output}")
	print(f"Saved fitness history to {history_output}")
	print(f"Saved vigueur summary to {summary_output}")
	print(f"Estimated threshold heart rate: {active_threshold} bpm")
	if activities:
		preview = [
			{
				"name": activity.get("name"),
				"type": activity.get("activity_type"),
				"start_date": activity.get("start_date"),
				"distance_km": activity.get("distance_km"),
				"estimated_tss": activity.get("estimated_tss"),
			}
			for activity in enriched_activities[:3]
		]
		print(json.dumps(preview, indent=2, ensure_ascii=True))
	if latest_load:
		print(json.dumps({"latest_load": latest_load}, indent=2, ensure_ascii=True))
	print(json.dumps({"vo2max": vo2max_summary}, indent=2, ensure_ascii=True))

	notion_page = None
	if push_to_notion and latest_load:
		from datetime import date, timedelta
		today = datetime.now(timezone.utc).date()
		week_start = today - timedelta(days=today.weekday())
		week_rows = [
			row for row in load_history
			if row["date"] >= week_start.isoformat()
		]
		notion_metrics = {
			"ctl": latest_load["ctl"],
			"atl": latest_load["atl"],
			"tsb": latest_load["tsb"],
			"tss": round(sum(row["tss"] for row in week_rows), 2),
			"vo2max": vo2max_summary.get("estimated_vo2max"),
			"distance_km": round(sum(row["distance_km"] for row in week_rows), 3),
			"moving_time_minutes": round(sum(row["moving_time_seconds"] for row in week_rows) / 60, 1),
		}
		try:
			notion_page = upsert_vigueur(notion_metrics)
			print("Notion: vigueur metrics pushed successfully.")
		except Exception as exc:
			print(f"Notion: push failed — {exc}")

	return {
		"activities": enriched_activities,
		"raw_output_path": raw_output_path,
		"parsed_output_path": parsed_output,
		"history_output_path": history_output,
		"summary_output_path": summary_output,
		"threshold_heart_rate": active_threshold,
		"load_history": load_history,
		"vo2max": vo2max_summary,
		"notion_page": notion_page,
	}


def main() -> int:
	parser = argparse.ArgumentParser(description="Fetch recent Strava activities and save a raw backup.")
	parser.add_argument("--days", type=int, default=90, help="Number of days of Strava activities to fetch (90+ recommandé pour un CTL/ATL fiable).")
	parser.add_argument("--per-page", type=int, default=100, help="Number of activities requested per Strava API page.")
	parser.add_argument(
		"--output",
		type=Path,
		default=None,
		help="Optional path for the raw JSON backup. Defaults to data/activities_raw.json.",
	)
	parser.add_argument(
		"--parsed-output",
		type=Path,
		default=None,
		help="Optional path for the parsed CSV export. Defaults to data/activities_parsed.csv.",
	)
	parser.add_argument(
		"--history-output",
		type=Path,
		default=None,
		help="Optional path for the fitness history CSV. Defaults to data/fitness_history.csv.",
	)
	parser.add_argument(
		"--summary-output",
		type=Path,
		default=None,
		help="Optional path for the vigueur summary JSON. Defaults to data/vigueur_summary.json.",
	)
	parser.add_argument(
		"--threshold-heart-rate",
		type=float,
		default=None,
		help="Optional threshold heart rate used for TSS estimation. Defaults to a value inferred from max and resting HR.",
	)
	parser.add_argument(
		"--max-heart-rate",
		type=float,
		default=200.0,
		help="Maximum heart rate used for VO2max and threshold estimates.",
	)
	parser.add_argument(
		"--resting-heart-rate",
		type=float,
		default=46.0,
		help="Resting heart rate used to infer threshold heart rate when not provided explicitly.",
	)
	parser.add_argument(
		"--no-notion",
		action="store_true",
		help="Skip pushing metrics to Notion.",
	)
	args = parser.parse_args()
	run(
		days=args.days,
		per_page=args.per_page,
		output_path=args.output,
		parsed_output_path=args.parsed_output,
		history_output_path=args.history_output,
		summary_output_path=args.summary_output,
		threshold_heart_rate=args.threshold_heart_rate,
		max_heart_rate=args.max_heart_rate,
		resting_heart_rate=args.resting_heart_rate,
		push_to_notion=not args.no_notion,
	)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
