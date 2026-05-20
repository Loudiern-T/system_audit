"""
Webhook server — points d'entrée pour les boutons Notion.

Endpoints GET (boutons Notion plan gratuit via "Ouvrir une URL") :
    /sync-health-data   — lance vigueur_bot (Strava → Notion)
    /sync-screen-time   — lance logos_bot   (Samsung ADB → Notion)

POST /sync-health-data avec header X-Webhook-Secret reste disponible
    pour une intégration future avec un forfait Notion Plus ou un webhook externe.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path=None):
        path = Path(dotenv_path) if dotenv_path else Path(".env")
        if not path.exists():
            return False
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
        return True

load_dotenv(ROOT_DIR / ".env")

_run_lock = threading.Lock()


def _run_vigueur_bot() -> str:
    from bots.vigueur_bot import run as vigueur_run
    result = vigueur_run()
    metrics = result.get("metrics", {})
    return json.dumps(
        {
            "status": "ok",
            "source_date": metrics.get("source_date"),
            "ctl": metrics.get("ctl"),
            "atl": metrics.get("atl"),
            "tsb": metrics.get("tsb"),
            "ctl_delta": metrics.get("ctl_delta"),
            "vo2max": metrics.get("vo2max"),
        },
        ensure_ascii=True,
    )


def _run_logos_bot() -> str:
    """Fetch + store + push to Notion."""
    from bots.logos_bot import run as logos_run
    result = logos_run(push_to_notion=True)
    summary = result.get("summary", {})
    return json.dumps(
        {
            "status": "ok",
            "total_screen_time_minutes": summary.get("total_screen_time_minutes"),
            "new_sessions_added": summary.get("new_sessions_added"),
            "top_apps": [a["name"] for a in summary.get("top_apps", [])],
        },
        ensure_ascii=True,
    )


def _run_logos_fetch_only() -> str:
    """Fetch + store only, no Notion push (used by daily cron)."""
    from bots.logos_bot import run as logos_run
    result = logos_run(push_to_notion=False)
    summary = result.get("summary", {})
    adb_error = summary.get("adb_error")
    return json.dumps(
        {
            "status": "ok" if adb_error is None else "adb_error",
            "total_screen_time_minutes": summary.get("total_screen_time_minutes"),
            "new_sessions_added": summary.get("new_sessions_added"),
            "adb_error": adb_error,
        },
        ensure_ascii=True,
    )


def _run_finance_notion() -> str:
    from core.finance_collector import display_all
    from core.notion_api import upsert_finance
    metrics = display_all()
    upsert_finance(metrics)
    return json.dumps(
        {
            "status": "ok",
            "net_worth": metrics.get("net_worth"),
            "pea": metrics.get("fortuneo_pea"),
            "av": metrics.get("linxea_av"),
        },
        ensure_ascii=True,
    )


def _verify_secret(request_secret: str | None) -> bool:
    expected = os.getenv("WEBHOOK_SECRET", "")
    if not expected:
        return True
    if not request_secret:
        return False
    return hmac.compare_digest(
        hashlib.sha256(request_secret.encode()).digest(),
        hashlib.sha256(expected.encode()).digest(),
    )


_STYLE = (
    "<style>body{font-family:sans-serif;max-width:480px;margin:80px auto;text-align:center}"
    "h2{color:#2ecc71}p{color:#555}</style>"
)

_HTML_BUSY = (
    '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
    "<title>Sync en cours</title></head><body>"
    "<h2>&#9203; Sync d&eacute;j&agrave; en cours</h2>"
    "<p>Un sync est d&eacute;j&agrave; actif. Patiente quelques instants puis ferme cette fen&ecirc;tre.</p>"
    "</body></html>"
).encode("utf-8")

_HTML_OK_VIGUEUR = (
    '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
    f"<title>Sync Health Data</title>{_STYLE}</head><body>"
    "<h2>&#9989; Sync Intervals.icu lanc&eacute;</h2>"
    "<p>Les donn&eacute;es Intervals.icu sont en cours de r&eacute;cup&eacute;ration.<br>"
    "La page Notion de cette semaine sera mise &agrave; jour dans quelques secondes.</p>"
    "<p><small>Tu peux fermer cet onglet.</small></p>"
    "</body></html>"
).encode("utf-8")

_HTML_OK_LOGOS = (
    '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
    f"<title>Sync Screen Time</title>{_STYLE}</head><body>"
    "<h2>&#9989; Sync Samsung lanc&eacute;</h2>"
    "<p>Les stats de temps d&apos;&eacute;cran sont en cours de r&eacute;cup&eacute;ration via ADB.<br>"
    "La page Notion de cette semaine sera mise &agrave; jour dans quelques secondes.</p>"
    "<p><small>Tu peux fermer cet onglet.</small></p>"
    "</body></html>"
).encode("utf-8")


_HTML_OK_FETCH = (
    '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
    f"<title>Fetch Screen Time</title>{_STYLE}</head><body>"
    "<h2>&#128190; Collecte lanc&eacute;e</h2>"
    "<p>Les sessions du jour sont en cours d&apos;enregistrement.<br>"
    "Aucune mise &agrave; jour Notion — utilisez le bouton de sync pour cela.</p>"
    "<p><small>Tu peux fermer cet onglet.</small></p>"
    "</body></html>"
).encode("utf-8")

_HTML_OK_FINANCE = (
    '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">'
    f"<title>Sync Finance</title>{_STYLE}</head><body>"
    "<h2>&#128200; Sync Finance lanc&eacute;</h2>"
    "<p>Le patrimoine est en cours de synchronisation.<br>"
    "La page Notion de cette semaine sera mise &agrave; jour dans quelques secondes.</p>"
    "<p><small>Tu peux fermer cet onglet.</small></p>"
    "</body></html>"
).encode("utf-8")

_ROUTES_GET = {
    "/sync-health-data": (_HTML_OK_VIGUEUR, _run_vigueur_bot),
    "/sync-screen-time": (_HTML_OK_LOGOS, _run_logos_bot),
    "/fetch-screen-time": (_HTML_OK_FETCH, _run_logos_fetch_only),
    "/sync-finance": (_HTML_OK_FINANCE, _run_finance_notion),
}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        route = self.path.rstrip("/")

        # Static finance dashboard — no lock, just serve the file
        if route == "/finance":
            self._serve_finance()
            return
        if route == "/finance/refresh":
            self._refresh_finance()
            return

        if route not in _ROUTES_GET:
            self._send(404, b"Not found", "text/plain")
            return

        if not _run_lock.acquire(blocking=False):
            self._send(409, _HTML_BUSY, "text/html")
            return

        html_ok, bot_fn = _ROUTES_GET[route]
        self._send(200, html_ok, "text/html")

        def _background():
            try:
                summary = bot_fn()
                print(f"[webhook] {route} complete: {summary}")
            except Exception as exc:
                print(f"[webhook] {route} failed: {exc}")
            finally:
                _run_lock.release()

        threading.Thread(target=_background, daemon=True).start()

    def do_POST(self) -> None:
        if self.path.rstrip("/") != "/sync-health-data":
            self._respond(404, {"error": "not found"})
            return

        secret = self.headers.get("X-Webhook-Secret")
        if not _verify_secret(secret):
            self._respond(401, {"error": "unauthorized"})
            return

        if not _run_lock.acquire(blocking=False):
            self._respond(409, {"error": "sync already in progress"})
            return

        self._respond(202, {"status": "accepted", "message": "sync started"})

        def _background():
            try:
                summary = _run_vigueur_bot()
                print(f"[webhook] sync complete: {summary}")
            except Exception as exc:
                print(f"[webhook] sync failed: {exc}")
            finally:
                _run_lock.release()

        threading.Thread(target=_background, daemon=True).start()

    def _serve_finance(self) -> None:
        dashboard = ROOT_DIR / "data" / "inbox" / "finance_dashboard.html"
        if not dashboard.exists():
            self._send(
                404,
                b"Dashboard non gen\xc3\xa9r\xc3\xa9. Lancez: python3 -m core.finance_viz",
                "text/plain; charset=utf-8",
            )
            return
        self._send(200, dashboard.read_bytes(), "text/html; charset=utf-8")

    def _refresh_finance(self) -> None:
        from core.finance_viz import main as viz_main
        viz_main()
        self._serve_finance()

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _respond(self, code: int, body: dict) -> None:
        payload = json.dumps(body).encode()
        self._send(code, payload, "application/json")

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[webhook] {self.address_string()} — {fmt % args}")


def _screen_time_scheduler() -> None:
    """
    Background thread: fetch screen time once per day.
    Checks every hour — if last fetch was more than 20 h ago, runs immediately.
    This way a suspended laptop catches up on startup instead of waiting until 23:30.
    On ADB failure, backs off 4 h before the next attempt to avoid hammering an
    unreachable phone.
    """
    # Give the server 30 s to start before the first check
    time.sleep(30)
    while True:
        sleep_seconds = 3600  # default: re-check in 1 h
        try:
            from core.screen_time_store import load_store
            store = load_store()
            last_fetched = store.get("last_fetched")
            if last_fetched is None:
                hours_since = 999.0
            else:
                last_dt = datetime.fromisoformat(last_fetched)
                hours_since = (datetime.now() - last_dt).total_seconds() / 3600

            if hours_since >= 20:
                print(f"[scheduler] {hours_since:.1f}h depuis le dernier fetch — collecte en cours…")
                result = json.loads(_run_logos_fetch_only())
                if result.get("status") == "ok":
                    print("[scheduler] collecte terminée.")
                else:
                    # ADB failed — back off 4 h to avoid hammering an unreachable device
                    print(f"[scheduler] collecte échouée (ADB) — prochain essai dans 4 h. Erreur : {result.get('adb_error')}")
                    sleep_seconds = 4 * 3600
        except Exception as exc:
            print(f"[scheduler] erreur : {exc}")
            sleep_seconds = 4 * 3600  # back off on unexpected errors too

        time.sleep(sleep_seconds)


def serve(host: str = "0.0.0.0", port: int = 8090) -> None:
    server = HTTPServer((host, port), _Handler)
    secret_status = "activé" if os.getenv("WEBHOOK_SECRET") else "DÉSACTIVÉ (aucun WEBHOOK_SECRET dans .env)"
    print(f"Webhook server démarré sur http://{host}:{port}")
    print(f"  GET  /sync-health-data   — Intervals.icu → Notion (vigueur)")
    print(f"  GET  /sync-screen-time   — Samsung ADB → store → Notion (logos)")
    print(f"  GET  /fetch-screen-time  — Samsung ADB → store only (cron quotidien)")
    print(f"  POST /sync-health-data   — secret: {secret_status}")
    threading.Thread(target=_screen_time_scheduler, daemon=True, name="screen-time-scheduler").start()
    print("  Scheduler : collecte auto toutes les ~20h (rattrapage au démarrage si manqué)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServeur arrêté.")
    finally:
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Webhook server pour le bouton Notion.")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args()
    serve(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
