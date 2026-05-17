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
        now = datetime.now(timezone.utc)
        week_start = (now - timedelta(days=now.weekday())).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        start_ms = int(week_start.timestamp() * 1000)
        end_ms = int(now.timestamp() * 1000)

        # Primary: cmd usagestats (requires shell permission, works via ADB)
        try:
            raw = self.shell(f"cmd usagestats query-usage-stats 1 {start_ms} {end_ms}")
            apps = _parse_cmd_output(raw)
            if apps:
                return sorted(apps, key=lambda x: x["foreground_minutes"], reverse=True)
        except Exception:
            pass

        # Fallback: parse dumpsys usagestats (always available via ADB shell)
        raw = self.shell("dumpsys usagestats")
        apps = _parse_dumpsys_weekly(raw, week_start)
        return sorted(apps, key=lambda x: x["foreground_minutes"], reverse=True)


def _parse_cmd_output(raw: str) -> list[dict]:
    """Parse `cmd usagestats query-usage-stats` output — one UsageStats{} per line."""
    pattern = re.compile(
        r"mPackageName=(?P<pkg>\S+?)(?:[,}]).*?mTotalTimeInForeground=(?P<ms>\d+)"
    )
    seen: dict[str, float] = {}
    for line in raw.splitlines():
        m = pattern.search(line)
        if not m:
            continue
        pkg = m.group("pkg")
        ms = int(m.group("ms"))
        if ms <= 0 or _is_system_package(pkg):
            continue
        seen[pkg] = seen.get(pkg, 0.0) + ms
    return [
        {
            "package": pkg,
            "name": _resolve_app_name(pkg),
            "foreground_minutes": round(ms_total / 60000, 1),
        }
        for pkg, ms_total in seen.items()
    ]


def _parse_dumpsys_weekly(raw: str, week_start: datetime) -> list[dict]:
    """
    Parse `dumpsys usagestats` and aggregate daily buckets that fall within the
    current week (week_start date through today).
    """
    seen: dict[str, float] = {}
    in_current_week = False
    current_pkg: str | None = None

    date_re = re.compile(r"Begin time:\s*(\d{4}-\d{2}-\d{2})")
    pkg_re = re.compile(r'^\s*package="?([^\s"]+)"?')
    time_re = re.compile(r"totalTimeInForeground=(\d+)")

    for line in raw.splitlines():
        date_m = date_re.search(line)
        if date_m:
            try:
                row_date = datetime.fromisoformat(date_m.group(1))
                in_current_week = row_date.date() >= week_start.date()
            except ValueError:
                in_current_week = False
            current_pkg = None
            continue

        if not in_current_week:
            continue

        pkg_m = pkg_re.match(line)
        if pkg_m:
            current_pkg = pkg_m.group(1)
            continue

        time_m = time_re.search(line)
        if time_m and current_pkg:
            if not _is_system_package(current_pkg):
                seen[current_pkg] = seen.get(current_pkg, 0.0) + int(time_m.group(1))
            current_pkg = None

    return [
        {
            "package": pkg,
            "name": _resolve_app_name(pkg),
            "foreground_minutes": round(ms / 60000, 1),
        }
        for pkg, ms in seen.items()
        if ms > 0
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
