from __future__ import annotations

import os
import re
import subprocess
from datetime import datetime, timedelta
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
}

# Package prefixes that are internal system services (not counted as screen time)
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
    "com.sec.android.app.launcher",  # Samsung home screen launcher
)

# Minimum session duration to record (avoids noise from accidental taps)
_MIN_SESSION_SECONDS = 5.0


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
        try:
            result = subprocess.run(
                ["adb", "connect", self.target],
                capture_output=True, text=True, timeout=8,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError(
                f"ADB connect vers {self.target} a expiré (8s) — "
                "vérifier que le Samsung est sur le même réseau WiFi et que "
                "le débogage WiFi ADB est activé (Paramètres → Options développeur)."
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


def _parse_events_to_sessions(raw: str, since: datetime) -> list[dict]:
    """
    Parse ACTIVITY_RESUMED/PAUSED events from dumpsys usagestats output.

    Returns a list of completed sessions:
        {package, name, start (ISO str), end (ISO str), duration_seconds}

    Deduplication anchor: (package, start) is unique per app session.
    SCREEN_NON_INTERACTIVE closes all open sessions at screen-off time.
    Sessions shorter than _MIN_SESSION_SECONDS are discarded (tap noise).
    """
    sessions: list[dict] = []
    active: dict[str, datetime] = {}  # package -> resumed_at
    screen_on = True
    now = datetime.now()

    for line in raw.splitlines():
        m = _EVENT_RE.search(line)
        if not m:
            continue
        try:
            ts = datetime.strptime(m.group("ts"), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue

        event_type = m.group("type")
        pkg = m.group("pkg")

        if event_type == "SCREEN_NON_INTERACTIVE":
            screen_on = False
            for p, start in list(active.items()):
                _maybe_add(sessions, p, start, min(ts, now), since)
            active.clear()

        elif event_type == "SCREEN_INTERACTIVE":
            screen_on = True

        elif event_type == "ACTIVITY_RESUMED":
            if screen_on and not _is_system_package(pkg):
                active[pkg] = ts

        elif event_type in ("ACTIVITY_PAUSED", "ACTIVITY_STOPPED"):
            if pkg in active:
                start = active.pop(pkg)
                _maybe_add(sessions, pkg, start, min(ts, now), since)

    # Close sessions still open when the dump was taken (app in foreground right now)
    for pkg, start in active.items():
        _maybe_add(sessions, pkg, start, now, since)

    return sessions


def _maybe_add(
    sessions: list[dict],
    pkg: str,
    start: datetime,
    end: datetime,
    since: datetime,
) -> None:
    """Add a session to the list if it passes the start and duration filters."""
    if start < since:
        start = since  # clip to week boundary instead of discarding
    dur = (end - start).total_seconds()
    if dur < _MIN_SESSION_SECONDS:
        return
    sessions.append({
        "package": pkg,
        "name": _resolve_app_name(pkg),
        "start": start.strftime("%Y-%m-%dT%H:%M:%S"),
        "end": end.strftime("%Y-%m-%dT%H:%M:%S"),
        "duration_seconds": round(dur, 1),
    })


def get_screen_time_summary(
    host: str | None = None,
    top_n: int = 5,
    min_minutes: float = 1.0,
) -> dict:
    """
    Fetch events from Samsung, merge into the persistent store,
    and return the aggregated weekly summary.
    """
    from src.collectors.screen_time_store import (
        aggregate_week,
        load_store,
        merge_sessions,
        purge_old_sessions,
        save_store,
        week_start_dt,
    )

    now = datetime.now()
    ws = week_start_dt()

    client = AdbClient(host=host)
    adb_error: str | None = None
    new_sessions: list[dict] = []
    try:
        client.connect()
        raw = client.shell("dumpsys usagestats")
        new_sessions = _parse_events_to_sessions(raw, ws)
    except RuntimeError as exc:
        adb_error = str(exc)
        print(f"[ADB] connexion échouée : {adb_error}")

    store = load_store()
    if adb_error is None:
        merged, added = merge_sessions(store["sessions"], new_sessions)
        store["sessions"] = purge_old_sessions(merged)
        store["last_fetched"] = now.strftime("%Y-%m-%dT%H:%M:%S")
        save_store(store)
        print(
            f"ADB: {len(new_sessions)} sessions parsées, "
            f"{added} nouvelles ajoutées, "
            f"{len(store['sessions'])} total en base."
        )
    else:
        added = 0
        print(
            f"ADB: collecte ignorée (erreur réseau) — "
            f"{len(store['sessions'])} sessions en cache utilisées."
        )

    weekly = aggregate_week(store["sessions"], ws)
    weekly = [a for a in weekly if a["foreground_minutes"] >= min_minutes]
    total_minutes = round(sum(a["foreground_minutes"] for a in weekly), 1)

    return {
        "total_screen_time_minutes": total_minutes,
        "top_apps": weekly[:top_n],
        "all_apps": weekly,
        "new_sessions_added": added,
        "adb_error": adb_error,
    }
