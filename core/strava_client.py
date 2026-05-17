from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from core.auth_manager import DEFAULT_SCOPES, StravaAuthManager, StravaAuthError


STRAVA_API_BASE_URL = "https://www.strava.com/api/v3"
ROOT_DIR = Path(__file__).resolve().parents[1]


class StravaClient:
    def __init__(self, auth_manager: StravaAuthManager | None = None, timeout: float = 15.0) -> None:
        self.auth_manager = auth_manager or StravaAuthManager(timeout=timeout)
        self.timeout = timeout

    def _request(self, method: str, path: str, *, params: dict | None = None) -> requests.Response:
        token = self.auth_manager.get_valid_token(required_scopes=DEFAULT_SCOPES)
        response = requests.request(
            method,
            f"{STRAVA_API_BASE_URL}{path}",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            timeout=self.timeout,
        )
        if response.status_code == 401:
            refreshed_token = self.auth_manager.refresh_access_token().access_token
            response = requests.request(
                method,
                f"{STRAVA_API_BASE_URL}{path}",
                headers={"Authorization": f"Bearer {refreshed_token}"},
                params=params,
                timeout=self.timeout,
            )
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            try:
                payload = response.json()
            except ValueError:
                payload = response.text
            raise StravaAuthError(f"Strava API request failed on {path}: {payload}") from exc
        return response

    def get_activities(
        self,
        *,
        after: datetime | None = None,
        before: datetime | None = None,
        per_page: int = 100,
        page: int = 1,
    ) -> list[dict]:
        params = {"per_page": per_page, "page": page}
        if after is not None:
            params["after"] = int(after.timestamp())
        if before is not None:
            params["before"] = int(before.timestamp())
        response = self._request("GET", "/athlete/activities", params=params)
        payload = response.json()
        if not isinstance(payload, list):
            raise StravaAuthError("Unexpected Strava activities response format.")
        return payload

    def get_recent_activities(self, *, days: int = 7, per_page: int = 100) -> list[dict]:
        now = datetime.now(timezone.utc)
        after = now - timedelta(days=days)
        activities = []
        page = 1
        page_size = max(1, min(per_page, 200))

        while True:
            page_items = self.get_activities(after=after, before=now, per_page=page_size, page=page)
            if not page_items:
                break
            activities.extend(page_items)
            if len(page_items) < page_size:
                break
            page += 1

        return activities

    @staticmethod
    def parse_activity(activity: dict) -> dict:
        distance_meters = activity.get("distance") or 0.0
        moving_time_seconds = activity.get("moving_time") or 0
        return {
            "activity_id": activity.get("id"),
            "name": activity.get("name"),
            "activity_type": activity.get("type") or activity.get("sport_type"),
            "sport_type": activity.get("sport_type") or activity.get("type"),
            "start_date": activity.get("start_date"),
            "start_date_local": activity.get("start_date_local"),
            "timezone": activity.get("timezone"),
            "moving_time_seconds": moving_time_seconds,
            "elapsed_time_seconds": activity.get("elapsed_time") or 0,
            "distance_meters": round(float(distance_meters), 2),
            "distance_km": round(float(distance_meters) / 1000, 3),
            "average_heartrate": activity.get("average_heartrate"),
            "max_heartrate": activity.get("max_heartrate"),
            "average_speed_mps": activity.get("average_speed"),
            "max_speed_mps": activity.get("max_speed"),
            "elevation_gain_m": activity.get("total_elevation_gain") or 0.0,
            "suffer_score": activity.get("suffer_score"),
            "device_name": activity.get("device_name"),
        }

    def parse_activities(self, activities: list[dict]) -> list[dict]:
        return [self.parse_activity(activity) for activity in activities]

    def save_activities_backup(self, activities: list[dict], output_path: Path | None = None) -> Path:
        destination = output_path or ROOT_DIR / "data" / "activities_raw.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(activities, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        return destination

    def save_parsed_activities_csv(self, activities: list[dict], output_path: Path | None = None) -> Path:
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
        ]
        with destination.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for activity in activities:
                writer.writerow(activity)
        return destination