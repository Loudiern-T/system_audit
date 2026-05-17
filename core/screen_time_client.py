from __future__ import annotations

import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(path=None):
        p = Path(path) if path else Path(".env")
        if not p.exists():
            return False
        for raw in p.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
        return True


ROOT_DIR = Path(__file__).resolve().parents[1]

_EVENT_RE = re.compile(
    r'time="(?P<ts>[^"]+)" type=(?P<type>\S+) package=(?P<pkg>\S+)'
)

# Human-readable names for well-known package IDs
KNOWN_APPS: dict[str, str] = {
    "com.instagram.android": "Instagram",
    "com.twitter.android": "X (Twitter)",
    "com.facebook.katana": "Facebook",
    "com.google.android.youtube": "YouTube",
    "com.whatsapp": "WhatsApp",
    "com.snapchat.android": "Snapchat",
    "com.reddit.frontpage": "Reddit",
    "com.netflix.mediaclient": "Netflix",
    "com.spotify.music": "Spotify",
    "com.google.android.gm": "Gmail",
    "com.android.chrome": "Chrome",
    "com.discord": "Discord",
    "com.telegram.messenger": "Telegram",
    "com.linkedin.android": "LinkedIn",
    "com.zhiliaoapp.musically": "TikTok",
    "com.samsung.android.health": "Samsung Health",
    "com.samsung.android.messaging": "Messages",
    "com.google.android.apps.maps": "Google Maps",
    "com.google.android.apps.photos": "Google Photos",
    "com.google.android.keep": "Google Keep",
    "com.duolingo": "Duolingo",
    "com.chess": "Chess.com",
    "com.google.android.calendar": "Google Calendar",
    "com.kakao.talk": "KakaoTalk",
    "notion.id": "Notion",
    "com.beeper.android": "Beeper",
    "fr.leboncoin": "Leboncoin",
    "com.google.android.apps.messaging": "Messages Google",
    "deezer.android.app": "Deezer",
    "com.supercell.brawlstars": "Brawl Stars",
    "com.google.android.apps.docs.editors.docs": "Google Docs",
    "com.google.android.apps.docs.editors.sheets": "Google Sheets",
    "com.google.android.apps.docs": "Google Drive",
    "com.google.android.youtube": "YouTube",
}

# Package prefixes that are internal system services (skipped in output)
_SYSTEM_PREFIXES = (
    "android",
    "com.android.",
    "com.google.android.gms",
    "com.google.android.gsf",
    "com.google.android.ext.services",
    "com.google.android.permissioncontroller",
    "com.sec.",
    "com.qualcomm.",
    "com.qti.",
    "com.mediatek.",
    "com.samsung.android.providers",
    "com.samsung.android.app.",
    "com.samsung.android.wifi",
    "com.samsung.android.bluetooth",
    "com.samsung.android.net.",
    "com.samsung.android.nfc",
    "com.samsung.android.server",
    "com.samsung.android.incallui",
    "com.samsung.android.dialer",
    "com.sec.android.app.launcher",  # Samsung home screen (not counted as screen time)
)


def _is_system_package(package: str) -> bool:
    return any(package == p or package.startswith(p) for p in _SYSTEM_PREFIXES)


def _resolve_app_name(package: str) -> str:
    if package in KNOWN_APPS:
        return KNOWN_APPS[package]
    parts = [p for p in package.split(".") if p not in ("com", "android", "app", "apps")]
    return parts[-1].capitalize() if parts else package


class AdbClient:
    def __init__(self, host: str | None = None, port: int = 5555, env_path: Path | None = None) -> None:
        load_dotenv(env_path or ROOT_DIR / ".env")
        self.host = host or os.getenv("SAMSUNG_ADB_HOST")
        if not self.host:
            raise RuntimeError(
                "IP du Samsung introuvable — définir SAMSUNG_ADB_HOST dans .env "
                "ou passer host= en paramètre."
            )
        self.port = port
        self.target = f"{self.host}:{self.port}"

    def connect(self) -> None:
        result = subprocess.run(
            ["adb", "connect", self.target],
            capture_output=True, text=True, timeout=15,
        )
        output = (result.stdout + result.stderr).lower()
        if "connected" not in output and "already" not in output:
            raise RuntimeError(
                f"ADB connect vers {self.target} a échoué : "
                f"{(result.stdout + result.stderr).strip()}"
            )

    def shell(self, command: str, timeout: int = 60) -> str:
        result = subprocess.run(
            ["adb", "-s", self.target, "shell", command],
            capture_output=True, text=True, timeout=timeout,
        )
        if result.returncode != 0:
            raise RuntimeError(f"ADB shell a échoué : {result.stderr.strip()}")
        return result.stdout

    def get_weekly_usage(self) -> list[dict]:
        """Return per-app foreground usage for the current week (Mon–now)."""
        now = datetime.now()  # local time, matches dumpsys timestamps
        week_start = (now - timedelta(days=now.weekday())).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        raw = self.shell("dumpsys usagestats")
        apps = _parse_events_weekly(raw, week_start, now)
        return sorted(apps, key=lambda x: x["foreground_minutes"], reverse=True)


def _parse_events_weekly(raw: str, week_start: datetime, now: datetime) -> list[dict]:
    """
    Compute per-app foreground time from ACTIVITY_RESUMED/PAUSED events.
    Only counts sessions that overlap with [week_start, now].
    Screen going off (SCREEN_NON_INTERACTIVE) ends all running sessions.
    """
    totals: dict[str, float] = {}
    active: dict[str, datetime] = {}  # package -> session start
    screen_on = True

    for line in raw.splitlines():
        m = _EVENT_RE.search(line)
        if not m:
            continue
        try:
            ts = datetime.strptime(m.group("ts"), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue

        if ts < week_start:
            continue

        event_type = m.group("type")
        pkg = m.group("pkg")

        if event_type == "SCREEN_NON_INTERACTIVE":
            screen_on = False
            for p, start in list(active.items()):
                elapsed = (min(ts, now) - max(start, week_start)).total_seconds()
                if elapsed > 0:
                    totals[p] = totals.get(p, 0.0) + elapsed
            active.clear()

        elif event_type == "SCREEN_INTERACTIVE":
            screen_on = True

        elif event_type == "ACTIVITY_RESUMED":
            if screen_on and not _is_system_package(pkg):
                active[pkg] = ts

        elif event_type in ("ACTIVITY_PAUSED", "ACTIVITY_STOPPED"):
            if pkg in active:
                start = active.pop(pkg)
                elapsed = (min(ts, now) - max(start, week_start)).total_seconds()
                if elapsed > 0:
                    totals[pkg] = totals.get(pkg, 0.0) + elapsed

    # Close any sessions still open at the time of the dump
    for pkg, start in active.items():
        elapsed = (now - max(start, week_start)).total_seconds()
        if elapsed > 0:
            totals[pkg] = totals.get(pkg, 0.0) + elapsed

    return [
        {
            "package": pkg,
            "name": _resolve_app_name(pkg),
            "foreground_minutes": round(secs / 60, 1),
        }
        for pkg, secs in totals.items()
        if secs >= 60
    ]


def get_screen_time_summary(
    host: str | None = None,
    top_n: int = 5,
    min_minutes: float = 1.0,
) -> dict:
    """Connect to Samsung via ADB WiFi and return weekly screen time summary."""
    client = AdbClient(host=host)
    client.connect()
    usage = client.get_weekly_usage()
    usage = [app for app in usage if app["foreground_minutes"] >= min_minutes]
    total_minutes = round(sum(app["foreground_minutes"] for app in usage), 1)
    return {
        "total_screen_time_minutes": total_minutes,
        "top_apps": usage[:top_n],
        "all_apps": usage,
    }
