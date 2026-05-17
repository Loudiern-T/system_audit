from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
from pathlib import Path
from statistics import median


ROOT_DIR = Path(__file__).resolve().parents[1]
CTL_TIME_CONSTANT = 42.0
ATL_TIME_CONSTANT = 7.0
DEFAULT_MAX_HEART_RATE = 200.0
DEFAULT_RESTING_HEART_RATE = 46.0
DEFAULT_RUN_SUFFER_TO_TSS = 0.95
DEFAULT_WALK_SUFFER_TO_TSS = 0.2
DEFAULT_STRENGTH_TSS_PER_HOUR = 35.0


@dataclass(slots=True)
class AthleteProfile:
    max_heart_rate: float = DEFAULT_MAX_HEART_RATE
    resting_heart_rate: float = DEFAULT_RESTING_HEART_RATE
    threshold_heart_rate: float | None = None

    def resolved_threshold_heart_rate(self) -> float:
        if self.threshold_heart_rate is not None:
            return round(float(self.threshold_heart_rate), 1)
        reserve = max(float(self.max_heart_rate) - float(self.resting_heart_rate), 1.0)
        return round(float(self.resting_heart_rate) + (reserve * 0.85), 1)


def parse_iso_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def normalized_activity_type(activity: dict) -> str:
    return str(activity.get("sport_type") or activity.get("activity_type") or "").strip().lower()


def estimate_threshold_heart_rate(
    activities: list[dict],
    fallback: float = 170.0,
    athlete_profile: AthleteProfile | None = None,
) -> float:
    if athlete_profile is not None:
        return athlete_profile.resolved_threshold_heart_rate()

    max_values = [
        float(activity["max_heartrate"])
        for activity in activities
        if activity.get("max_heartrate") is not None
    ]
    if not max_values:
        return fallback
    estimated = max(max_values) * 0.9
    return round(min(max(estimated, 150.0), 195.0), 1)


def estimate_heart_rate_based_tss(activity: dict, threshold_heart_rate: float) -> float:
    moving_time_seconds = float(activity.get("moving_time_seconds") or 0.0)
    if moving_time_seconds <= 0:
        return 0.0

    average_heartrate = activity.get("average_heartrate")
    if average_heartrate is None or threshold_heart_rate <= 0:
        return 0.0

    moving_hours = moving_time_seconds / 3600.0
    intensity_factor = min(max(float(average_heartrate) / threshold_heart_rate, 0.0), 1.5)
    return round(moving_hours * (intensity_factor ** 2) * 100.0, 2)


def estimate_tss(
    activity: dict,
    threshold_heart_rate: float,
    athlete_profile: AthleteProfile | None = None,
) -> float:
    moving_time_seconds = float(activity.get("moving_time_seconds") or 0.0)
    if moving_time_seconds <= 0:
        return 0.0

    activity_type = normalized_activity_type(activity)
    suffer_score = activity.get("suffer_score")
    moving_hours = moving_time_seconds / 3600.0

    if activity_type == "run" and suffer_score is not None:
        return round(float(suffer_score) * DEFAULT_RUN_SUFFER_TO_TSS, 2)

    if activity_type == "weighttraining":
        return round(moving_hours * DEFAULT_STRENGTH_TSS_PER_HOUR, 2)

    if activity_type == "walk":
        if suffer_score is not None:
            return round(float(suffer_score) * DEFAULT_WALK_SUFFER_TO_TSS, 2)
        return round(moving_hours * 8.0, 2)

    if suffer_score is not None:
        return round(float(suffer_score), 2)

    return estimate_heart_rate_based_tss(activity, threshold_heart_rate)


def enrich_activities_with_tss(
    activities: list[dict],
    threshold_heart_rate: float | None = None,
    athlete_profile: AthleteProfile | None = None,
) -> tuple[list[dict], float]:
    active_threshold = threshold_heart_rate or estimate_threshold_heart_rate(
        activities,
        athlete_profile=athlete_profile,
    )
    enriched = []
    for activity in activities:
        item = dict(activity)
        item["estimated_tss"] = estimate_tss(item, active_threshold, athlete_profile=athlete_profile)
        enriched.append(item)
    return enriched, active_threshold


def compute_daily_load(
    activities: list[dict],
    *,
    initial_ctl: float = 0.0,
    initial_atl: float = 0.0,
) -> list[dict]:
    if not activities:
        return []

    daily = defaultdict(lambda: {"tss": 0.0, "distance_km": 0.0, "moving_time_seconds": 0, "activity_count": 0})
    for activity in activities:
        start_date = activity.get("start_date")
        if not start_date:
            continue
        activity_date = parse_iso_datetime(start_date).date()
        bucket = daily[activity_date]
        bucket["tss"] += float(activity.get("estimated_tss") or 0.0)
        bucket["distance_km"] += float(activity.get("distance_km") or 0.0)
        bucket["moving_time_seconds"] += int(activity.get("moving_time_seconds") or 0)
        bucket["activity_count"] += 1

    ordered_dates = sorted(daily)
    current_date = ordered_dates[0]
    end_date = ordered_dates[-1]
    ctl = float(initial_ctl)
    atl = float(initial_atl)
    history = []

    while current_date <= end_date:
        metrics = daily.get(current_date, {"tss": 0.0, "distance_km": 0.0, "moving_time_seconds": 0, "activity_count": 0})
        tss = float(metrics["tss"])
        ctl = ctl + ((tss - ctl) / CTL_TIME_CONSTANT)
        atl = atl + ((tss - atl) / ATL_TIME_CONSTANT)
        tsb = ctl - atl
        history.append(
            {
                "date": current_date.isoformat(),
                "tss": round(tss, 2),
                "ctl": round(ctl, 2),
                "atl": round(atl, 2),
                "tsb": round(tsb, 2),
                "distance_km": round(float(metrics["distance_km"]), 3),
                "moving_time_seconds": int(metrics["moving_time_seconds"]),
                "activity_count": int(metrics["activity_count"]),
            }
        )
        current_date += timedelta(days=1)

    return history


def estimate_vo2max(
    activities: list[dict],
    threshold_heart_rate: float,
    athlete_profile: AthleteProfile | None = None,
) -> dict:
    candidates = []
    max_heart_rate = float(athlete_profile.max_heart_rate) if athlete_profile else None

    for activity in activities:
        sport_type = normalized_activity_type(activity)
        average_heartrate = activity.get("average_heartrate")
        average_speed_mps = activity.get("average_speed_mps")
        moving_time_seconds = float(activity.get("moving_time_seconds") or 0.0)
        if sport_type != "run":
            continue
        if average_heartrate is None or average_speed_mps is None or moving_time_seconds < 1200:
            continue

        if max_heart_rate:
            effort_ratio = float(average_heartrate) / max_heart_rate
        else:
            effort_ratio = float(average_heartrate) / threshold_heart_rate if threshold_heart_rate else 0.0

        if effort_ratio <= 0.72 or effort_ratio >= 0.9:
            continue
        speed_m_min = float(average_speed_mps) * 60.0
        oxygen_cost = 3.5 + (0.2 * speed_m_min)
        vo2max = oxygen_cost / effort_ratio
        candidates.append(
            {
                "activity_id": activity.get("activity_id"),
                "name": activity.get("name"),
                "start_date": activity.get("start_date"),
                "vo2max": round(min(max(vo2max, 20.0), 90.0), 2),
            }
        )

    if not candidates:
        return {"estimated_vo2max": None, "samples": 0, "source_activities": []}

    return {
        "estimated_vo2max": round(median(item["vo2max"] for item in candidates), 2),
        "samples": len(candidates),
        "source_activities": candidates,
    }


def save_activities_csv(activities: list[dict], output_path: Path | None = None) -> Path:
    destination = output_path or ROOT_DIR / "data" / "activities_parsed.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "activity_id",
        "name",
        "activity_type",
        "sport_type",
        "start_date",
        "start_date_local",
        "timezone",
        "moving_time_seconds",
        "elapsed_time_seconds",
        "distance_meters",
        "distance_km",
        "average_heartrate",
        "max_heartrate",
        "average_speed_mps",
        "max_speed_mps",
        "elevation_gain_m",
        "suffer_score",
        "device_name",
        "estimated_tss",
    ]
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for activity in activities:
            writer.writerow(activity)
    return destination


def save_fitness_history(history: list[dict], output_path: Path | None = None) -> Path:
    destination = output_path or ROOT_DIR / "data" / "fitness_history.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "date",
        "tss",
        "ctl",
        "atl",
        "tsb",
        "distance_km",
        "moving_time_seconds",
        "activity_count",
    ]
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in history:
            writer.writerow(row)
    return destination


def load_last_fitness_state(history_path: Path | None = None) -> tuple[float, float]:
    """Return (ctl, atl) from the last row of fitness_history.csv, or (0, 0) if unavailable."""
    path = history_path or ROOT_DIR / "data" / "fitness_history.csv"
    if not path.exists():
        return 0.0, 0.0
    last_ctl, last_atl = 0.0, 0.0
    try:
        with path.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("ctl") and row.get("atl"):
                    last_ctl = float(row["ctl"])
                    last_atl = float(row["atl"])
    except (ValueError, KeyError):
        return 0.0, 0.0
    return last_ctl, last_atl


def save_summary(summary: dict, output_path: Path | None = None) -> Path:
    destination = output_path or ROOT_DIR / "data" / "vigueur_summary.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(summary, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return destination