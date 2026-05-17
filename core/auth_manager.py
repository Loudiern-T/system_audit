from __future__ import annotations

import argparse
import json
import re
import secrets
import threading
import time
import webbrowser
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Iterable
from urllib.parse import parse_qs, urlencode, urlparse

import requests
import os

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
			cleaned_value = value.strip().strip("\"").strip("'")
			os.environ.setdefault(key.strip(), cleaned_value)
		return True


STRAVA_AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
STRAVA_TOKEN_URL = "https://www.strava.com/oauth/token"
DEFAULT_SCOPES = ("read", "activity:read_all")
REFRESH_GRACE_SECONDS = 120
ROOT_DIR = Path(__file__).resolve().parents[1]


class StravaAuthError(RuntimeError):
	pass


class StravaScopeError(StravaAuthError):
	pass


@dataclass(slots=True)
class StravaTokens:
	access_token: str
	refresh_token: str
	expires_at: int | None = None
	token_type: str = "Bearer"
	scope: str | None = None

	@classmethod
	def from_mapping(cls, payload: dict) -> "StravaTokens":
		access_token = payload.get("access_token")
		refresh_token = payload.get("refresh_token")
		if not access_token or not refresh_token:
			raise StravaAuthError("Missing Strava access or refresh token.")
		expires_at = payload.get("expires_at")
		return cls(
			access_token=access_token,
			refresh_token=refresh_token,
			expires_at=int(expires_at) if expires_at else None,
			token_type=payload.get("token_type", "Bearer"),
			scope=payload.get("scope"),
		)

	def to_mapping(self) -> dict:
		payload = {
			"access_token": self.access_token,
			"refresh_token": self.refresh_token,
			"token_type": self.token_type,
		}
		if self.expires_at is not None:
			payload["expires_at"] = self.expires_at
		if self.scope:
			payload["scope"] = self.scope
		return payload


class StravaAuthManager:
	def __init__(
		self,
		env_path: Path | None = None,
		tokens_path: Path | None = None,
		redirect_host: str = "127.0.0.1",
		redirect_port: int = 8000,
		timeout: float = 15.0,
	) -> None:
		self.env_path = env_path or ROOT_DIR / ".env"
		self.tokens_path = tokens_path or ROOT_DIR / "tokens.json"
		self.redirect_host = redirect_host
		self.redirect_port = redirect_port
		self.timeout = timeout
		load_dotenv(self.env_path)
		self.client_id = self._require_env("CLIENT_ID")
		self.client_secret = self._require_env("CLIENT_SECRET")

	def _require_env(self, key: str) -> str:
		value = os.getenv(key)
		if not value:
			raise StravaAuthError(f"Missing required environment variable: {key}")
		return value

	def _read_tokens_file(self) -> dict | None:
		if not self.tokens_path.exists():
			return None
		try:
			return json.loads(self.tokens_path.read_text(encoding="utf-8"))
		except json.JSONDecodeError as exc:
			raise StravaAuthError(f"Invalid JSON in {self.tokens_path.name}") from exc

	def _seed_from_env(self) -> dict | None:
		access_token = os.getenv("ACCESS_TOKEN")
		refresh_token = os.getenv("REFRESH_TOKEN")
		if not access_token or not refresh_token:
			return None
		expires_at = os.getenv("STRAVA_EXPIRES_AT") or os.getenv("EXPIRES_AT")
		scope = os.getenv("STRAVA_SCOPE") or os.getenv("SCOPE")
		payload = {
			"access_token": access_token,
			"refresh_token": refresh_token,
			"token_type": os.getenv("TOKEN_TYPE", "Bearer"),
		}
		if expires_at:
			payload["expires_at"] = int(expires_at)
		if scope:
			payload["scope"] = scope
		return payload

	def load_tokens(self) -> StravaTokens | None:
		payload = self._read_tokens_file() or self._seed_from_env()
		if not payload:
			return None
		return StravaTokens.from_mapping(payload)

	def save_tokens(self, tokens: StravaTokens) -> None:
		self.tokens_path.write_text(
			json.dumps(tokens.to_mapping(), indent=2, ensure_ascii=True) + "\n",
			encoding="utf-8",
		)

	@staticmethod
	def _normalize_scopes(scopes: Iterable[str] | str | None) -> set[str]:
		if scopes is None:
			return set()
		if isinstance(scopes, str):
			return {scope.strip() for scope in re.split(r"[\s,]+", scopes) if scope.strip()}
		return {scope.strip() for scope in scopes if scope.strip()}

	def has_required_scopes(
		self,
		tokens: StravaTokens,
		required_scopes: Iterable[str] | None = None,
	) -> bool:
		required = self._normalize_scopes(required_scopes)
		if not required:
			return True
		available = self._normalize_scopes(tokens.scope)
		return required.issubset(available)

	def build_authorization_url(self, scopes: Iterable[str] | None = None, state: str | None = None) -> str:
		scope_value = ",".join(scopes or DEFAULT_SCOPES)
		params = {
			"client_id": self.client_id,
			"redirect_uri": self.redirect_uri,
			"response_type": "code",
			"approval_prompt": "auto",
			"scope": scope_value,
		}
		if state:
			params["state"] = state
		return f"{STRAVA_AUTHORIZE_URL}?{urlencode(params)}"

	@property
	def redirect_uri(self) -> str:
		return f"http://{self.redirect_host}:{self.redirect_port}/exchange_token"

	def exchange_code_for_tokens(self, code: str) -> StravaTokens:
		response = requests.post(
			STRAVA_TOKEN_URL,
			data={
				"client_id": self.client_id,
				"client_secret": self.client_secret,
				"code": code,
				"grant_type": "authorization_code",
			},
			timeout=self.timeout,
		)
		self._raise_for_status(response, "authorization code exchange")
		tokens = StravaTokens.from_mapping(response.json())
		self.save_tokens(tokens)
		return tokens

	def refresh_access_token(self, refresh_token: str | None = None) -> StravaTokens:
		active_refresh_token = refresh_token
		if active_refresh_token is None:
			saved_tokens = self.load_tokens()
			if saved_tokens is None:
				raise StravaAuthError("No refresh token available. Run the authorization flow first.")
			active_refresh_token = saved_tokens.refresh_token

		response = requests.post(
			STRAVA_TOKEN_URL,
			data={
				"client_id": self.client_id,
				"client_secret": self.client_secret,
				"grant_type": "refresh_token",
				"refresh_token": active_refresh_token,
			},
			timeout=self.timeout,
		)
		self._raise_for_status(response, "token refresh")
		payload = response.json()

		previous_tokens = self.load_tokens()
		if previous_tokens and not payload.get("scope"):
			payload["scope"] = previous_tokens.scope

		tokens = StravaTokens.from_mapping(payload)
		self.save_tokens(tokens)
		return tokens

	def authorize(
		self,
		scopes: Iterable[str] | None = None,
		use_local_server: bool = True,
		server_timeout: float = 180.0,
	) -> StravaTokens:
		requested_scopes = tuple(scopes or DEFAULT_SCOPES)
		state = secrets.token_urlsafe(16)
		authorization_url = self.build_authorization_url(scopes=requested_scopes, state=state)
		code = None

		if use_local_server:
			code = self._wait_for_code_via_server(authorization_url, expected_state=state, timeout=server_timeout)

		if code is None:
			code = self._prompt_for_code(authorization_url)

		return self.exchange_code_for_tokens(code)

	def _wait_for_code_via_server(self, authorization_url: str, expected_state: str, timeout: float) -> str | None:
		result: dict[str, str] = {}
		error: dict[str, str] = {}

		class CallbackHandler(BaseHTTPRequestHandler):
			def do_GET(self) -> None:  # noqa: N802
				parsed = urlparse(self.path)
				query = parse_qs(parsed.query)
				if parsed.path != "/exchange_token":
					self.send_response(404)
					self.end_headers()
					return

				returned_state = query.get("state", [""])[0]
				if returned_state and returned_state != expected_state:
					error["message"] = "State mismatch received from Strava callback."
					self.send_response(400)
					self.end_headers()
					self.wfile.write(b"State mismatch. You can close this window.")
					return

				if "error" in query:
					error["message"] = query["error"][0]
					self.send_response(400)
					self.end_headers()
					self.wfile.write(b"Authorization failed. You can close this window.")
					return

				if "code" not in query:
					error["message"] = "No authorization code received in callback."
					self.send_response(400)
					self.end_headers()
					self.wfile.write(b"Missing authorization code. You can close this window.")
					return

				result["code"] = query["code"][0]
				self.send_response(200)
				self.end_headers()
				self.wfile.write(b"Strava authorization received. You can close this window.")

			def log_message(self, format: str, *args: object) -> None:
				return

		server = HTTPServer((self.redirect_host, self.redirect_port), CallbackHandler)
		server.timeout = 1

		def _serve() -> None:
			deadline = time.time() + timeout
			while time.time() < deadline and "code" not in result and "message" not in error:
				server.handle_request()

		thread = threading.Thread(target=_serve, daemon=True)
		thread.start()

		print("Open this URL in your browser to authorize Strava access:")
		print(authorization_url)
		try:
			webbrowser.open(authorization_url)
		except Exception:
			pass

		thread.join(timeout + 1)
		server.server_close()

		if "message" in error:
			raise StravaAuthError(error["message"])
		return result.get("code")

	def _prompt_for_code(self, authorization_url: str) -> str:
		print("Open this URL in your browser to authorize Strava access:")
		print(authorization_url)
		redirected_url = input(
			"Paste the full redirected URL or the authorization code returned by Strava: "
		).strip()
		if not redirected_url:
			raise StravaAuthError("No authorization code provided.")

		if redirected_url.startswith("http"):
			parsed = urlparse(redirected_url)
			query = parse_qs(parsed.query)
			code = query.get("code", [None])[0]
		else:
			code = redirected_url

		if not code:
			raise StravaAuthError("Could not extract an authorization code from the provided input.")
		return code

	def get_valid_token(
		self,
		required_scopes: Iterable[str] | None = None,
		allow_authorize: bool = False,
	) -> str:
		tokens = self.load_tokens()

		if tokens is None:
			if not allow_authorize:
				raise StravaAuthError("No stored Strava tokens found. Run authorization first.")
			tokens = self.authorize(scopes=required_scopes)

		expires_at = tokens.expires_at or 0
		if expires_at <= int(time.time()) + REFRESH_GRACE_SECONDS:
			tokens = self.refresh_access_token(tokens.refresh_token)

		if required_scopes and not self.has_required_scopes(tokens, required_scopes):
			if tokens.scope is None:
				tokens = self.refresh_access_token(tokens.refresh_token)
			if not self.has_required_scopes(tokens, required_scopes):
				if not allow_authorize:
					required = ", ".join(required_scopes)
					raise StravaScopeError(
						f"Stored Strava token is missing required scopes: {required}. Run authorization again."
					)
				tokens = self.authorize(scopes=required_scopes)

		return tokens.access_token

	@staticmethod
	def _raise_for_status(response: requests.Response, action: str) -> None:
		try:
			response.raise_for_status()
		except requests.HTTPError as exc:
			try:
				payload = response.json()
			except ValueError:
				payload = response.text
			raise StravaAuthError(f"Strava {action} failed: {payload}") from exc


def _build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(description="Manage Strava OAuth tokens.")
	subparsers = parser.add_subparsers(dest="command", required=True)

	authorize_parser = subparsers.add_parser("authorize", help="Run the Strava authorization flow.")
	authorize_parser.add_argument(
		"--manual",
		action="store_true",
		help="Disable the local callback server and prompt for the redirected URL manually.",
	)
	authorize_parser.add_argument(
		"--scopes",
		default=",".join(DEFAULT_SCOPES),
		help="Comma-separated Strava scopes to request.",
	)

	subparsers.add_parser("token", help="Print whether a valid token is available.")
	return parser


def main() -> int:
	parser = _build_parser()
	args = parser.parse_args()
	manager = StravaAuthManager()

	if args.command == "authorize":
		scopes = [scope.strip() for scope in args.scopes.split(",") if scope.strip()]
		tokens = manager.authorize(scopes=scopes, use_local_server=not args.manual)
		print(f"Saved Strava tokens to {manager.tokens_path}")
		if tokens.scope:
			print(f"Granted scopes: {tokens.scope}")
		if tokens.expires_at:
			print(f"Token expires at unix timestamp: {tokens.expires_at}")
		return 0

	manager.get_valid_token(required_scopes=DEFAULT_SCOPES)
	print("A valid Strava token is available.")
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
