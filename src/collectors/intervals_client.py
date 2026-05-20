from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path: Path | str | None = None) -> bool:
        path = Path(dotenv_path) if dotenv_path else Path(".env")
        if not path.exists():
            return False
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        return True


INTERVALS_API_BASE = "https://intervals.icu/api/v1"
ROOT_DIR = Path(__file__).resolve().parents[1]


class IntervalsAPIError(RuntimeError):
    pass


class IntervalsClient:
    def __init__(
        self,
        athlete_id: str | None = None,
        api_key: str | None = None,
        env_path: Path | None = None,
        timeout: float = 15.0,
    ) -> None:
        load_dotenv(env_path or ROOT_DIR / ".env")
        self.athlete_id = (
            athlete_id
            or os.getenv("INTERVALS_ATHLETE_ID")
            or os.getenv("ATHLETE_ID")
        )
        resolved_key = (
            api_key
            or os.getenv("INTERVALS_API_KEY")
            or os.getenv("API_KEY")
        )
        if not self.athlete_id:
            raise IntervalsAPIError("Missing env var: ATHLETE_ID or INTERVALS_ATHLETE_ID")
        if not resolved_key:
            raise IntervalsAPIError("Missing env var: API_KEY or INTERVALS_API_KEY")
        # Intervals.icu HTTP Basic auth: username="API_KEY", password=<key>
        self._auth = ("API_KEY", resolved_key)
        self.timeout = timeout

    def _get(self, path: str, params: dict | None = None) -> dict | list:
        try:
            response = requests.get(
                f"{INTERVALS_API_BASE}{path}",
                auth=self._auth,
                params=params,
                timeout=self.timeout,
            )
        except requests.ConnectionError as exc:
            raise IntervalsAPIError(f"Connection error reaching Intervals.icu: {exc}") from exc
        except requests.Timeout as exc:
            raise IntervalsAPIError(f"Timeout reaching Intervals.icu after {self.timeout}s") from exc
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            try:
                payload = response.json()
            except ValueError:
                payload = response.text
            raise IntervalsAPIError(
                f"Intervals.icu HTTP {response.status_code} on {path}: {payload}"
            ) from exc
        return response.json()

    def get_wellness(
        self,
        oldest: str | None = None,
        newest: str | None = None,
        lookback_days: int = 7,
    ) -> list[dict]:
        today = datetime.now(timezone.utc).date()
        params = {
            "oldest": oldest or (today - timedelta(days=lookback_days)).isoformat(),
            "newest": newest or today.isoformat(),
        }
        result = self._get(f"/athlete/{self.athlete_id}/wellness", params=params)
        if not isinstance(result, list):
            raise IntervalsAPIError(f"Unexpected wellness response format: {type(result)}")
        return result

    def _get_athlete_vo2max(self) -> float | None:
        try:
            profile = self._get(f"/athlete/{self.athlete_id}")
            return profile.get("vo2max") if isinstance(profile, dict) else None
        except IntervalsAPIError:
            return None

    def get_latest_metrics(self) -> dict:
        """
        Return a clean dict with CTL, ATL, TSB, VO2max and CTL week-over-week delta.
        Fetches 21 days so we always have both the current and the J-7 reference.
        Raises IntervalsAPIError on connection or data issues.
        """
        from datetime import date as _date

        entries = self.get_wellness(lookback_days=21)

        # Index entries by date string, keep only those with CTL data
        by_date: dict[str, dict] = {
            e["id"]: e for e in entries if e.get("ctl") is not None
        }

        if not by_date:
            raise IntervalsAPIError(
                "No wellness entries with CTL data found in the last 21 days."
            )

        latest_date_str = max(by_date)
        latest = by_date[latest_date_str]

        ctl_raw = latest.get("ctl")
        atl_raw = latest.get("atl")
        ctl = round(float(ctl_raw), 2) if ctl_raw is not None else None
        atl = round(float(atl_raw), 2) if atl_raw is not None else None
        tsb = round(ctl - atl, 2) if ctl is not None and atl is not None else None

        # CTL delta : current vs 7 days ago (closest available entry on or before J-7)
        ctl_delta: float | None = None
        if ctl is not None:
            prev_target = (_date.fromisoformat(latest_date_str) - timedelta(days=7)).isoformat()
            candidates = [d for d in by_date if d <= prev_target]
            if candidates:
                ctl_prev = round(float(by_date[max(candidates)]["ctl"]), 2)
                ctl_delta = round(ctl - ctl_prev, 2)

        vo2max_raw = latest.get("vo2max") or self._get_athlete_vo2max()
        vo2max = round(float(vo2max_raw), 2) if vo2max_raw is not None else None

        return {
            "ctl": ctl,
            "atl": atl,
            "tsb": tsb,
            "ctl_delta": ctl_delta,
            "vo2max": vo2max,
            "source_date": latest_date_str,
        }
