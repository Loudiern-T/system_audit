"""
Webhook server — point d'entrée pour le bouton Notion "Sync health data".

Lancer :
    python3 -m bots.webhook_server            # port 8080 par défaut
    python3 -m bots.webhook_server --port 9000

Exposer publiquement (requis pour Notion) :
    ngrok http 8080

Configurer le bouton Notion :
    1. Base Notion → Properties → + → Button → nommer "Sync health data"
    2. Automation → "When button clicked" → "Send webhook"
       URL    : https://<ton-tunnel>.ngrok.io/sync-health-data
       Method : POST
       Header : X-Webhook-Secret = <valeur de WEBHOOK_SECRET dans .env>
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import threading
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


def _run_bot() -> str:
    from bots.vigueur_bot import run as vigueur_run
    result = vigueur_run()
    latest = result.get("load_history", [{}])[-1] if result.get("load_history") else {}
    vo2max = (result.get("vo2max") or {}).get("estimated_vo2max")
    return json.dumps(
        {
            "status": "ok",
            "activities": len(result.get("activities", [])),
            "ctl": latest.get("ctl"),
            "atl": latest.get("atl"),
            "tsb": latest.get("tsb"),
            "vo2max": vo2max,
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


class _Handler(BaseHTTPRequestHandler):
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
                summary = _run_bot()
                print(f"[webhook] sync complete: {summary}")
            except Exception as exc:
                print(f"[webhook] sync failed: {exc}")
            finally:
                _run_lock.release()

        threading.Thread(target=_background, daemon=True).start()

    def _respond(self, code: int, body: dict) -> None:
        payload = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[webhook] {self.address_string()} — {fmt % args}")


def serve(host: str = "0.0.0.0", port: int = 8080) -> None:
    server = HTTPServer((host, port), _Handler)
    secret_status = "activé" if os.getenv("WEBHOOK_SECRET") else "DÉSACTIVÉ (aucun WEBHOOK_SECRET dans .env)"
    print(f"Webhook server démarré sur http://{host}:{port}")
    print(f"Endpoint : POST /sync-health-data")
    print(f"Secret   : {secret_status}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServeur arrêté.")
    finally:
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Webhook server pour le bouton Notion.")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    serve(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
