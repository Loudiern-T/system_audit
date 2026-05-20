from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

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


NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"
ROOT_DIR = Path(__file__).resolve().parents[1]


class NotionAPIError(RuntimeError):
    pass


class NotionClient:
    def __init__(self, api_key: str | None = None, env_path: Path | None = None) -> None:
        load_dotenv(env_path or ROOT_DIR / ".env")
        resolved_key = api_key or os.getenv("NOTION_API_KEY")
        if not resolved_key:
            raise NotionAPIError("Missing NOTION_API_KEY environment variable.")
        self._headers = {
            "Authorization": f"Bearer {resolved_key}",
            "Notion-Version": NOTION_VERSION,
            "Content-Type": "application/json",
        }

    def _request(self, method: str, path: str, **kwargs: Any) -> dict:
        response = requests.request(
            method,
            f"{NOTION_API_BASE}{path}",
            headers=self._headers,
            timeout=15,
            **kwargs,
        )
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            try:
                payload = response.json()
            except ValueError:
                payload = response.text
            raise NotionAPIError(f"Notion API error on {method} {path}: {payload}") from exc
        return response.json()

    def query_database(self, database_id: str, filter_payload: dict | None = None) -> list[dict]:
        body: dict = {"page_size": 100}
        if filter_payload:
            body["filter"] = filter_payload
        result = self._request("POST", f"/databases/{database_id}/query", json=body)
        return result.get("results", [])

    def create_page(self, database_id: str, properties: dict) -> dict:
        body = {
            "parent": {"database_id": database_id},
            "properties": properties,
        }
        return self._request("POST", "/pages", json=body)

    def update_page(self, page_id: str, properties: dict) -> dict:
        return self._request("PATCH", f"/pages/{page_id}", json={"properties": properties})

    def patch_database(self, database_id: str, properties: dict) -> dict:
        """Add or update schema properties on a database (creates columns if missing)."""
        return self._request("PATCH", f"/databases/{database_id}", json={"properties": properties})


def _week_start(for_date: date | None = None) -> date:
    target = for_date or datetime.now(timezone.utc).date()
    return target - timedelta(days=target.weekday())


def _week_end(week_start: date) -> date:
    return week_start + timedelta(days=6)


def _build_vigueur_properties(metrics: dict) -> dict:
    props: dict = {}
    field_map = {
        "ctl": "CTL",
        "atl": "ATL",
        "tsb": "TSB",
        "ctl_delta": "CTL Δ S-1",
        "tss": "TSS",
        "vo2max": "VO2max",
        "distance_km": "Distance (km)",
        "moving_time_minutes": "Temps (min)",
    }
    for key, notion_name in field_map.items():
        value = metrics.get(key)
        if value is not None:
            props[notion_name] = {"number": round(float(value), 2)}
    return props


def find_week_page(client: NotionClient, database_id: str, week_start: date) -> dict | None:
    filter_payload = {
        "and": [
            {
                "property": "Date",
                "date": {"on_or_after": week_start.isoformat()},
            },
            {
                "property": "Date",
                "date": {"on_or_before": _week_end(week_start).isoformat()},
            },
        ]
    }
    pages = client.query_database(database_id, filter_payload=filter_payload)
    return pages[0] if pages else None


def create_week_page(client: NotionClient, database_id: str, week_start: date) -> dict:
    week_label = f"Audit S{week_start.isocalendar().week:02d} – {week_start.strftime('%d/%m/%Y')}"
    properties = {
        "Name": {"title": [{"text": {"content": week_label}}]},
        "Date": {"date": {"start": week_start.isoformat()}},
    }
    return client.create_page(database_id, properties)


def _build_screen_time_properties(metrics: dict) -> dict:
    props: dict = {}
    if metrics.get("screen_time_minutes") is not None:
        props["Temps écran (min)"] = {"number": round(float(metrics["screen_time_minutes"]), 1)}
    if metrics.get("top_apps_text") is not None:
        props["Top apps"] = {
            "rich_text": [{"text": {"content": str(metrics["top_apps_text"])[:2000]}}]
        }
    return props


def upsert_screen_time(
    metrics: dict,
    database_id: str | None = None,
    target_date: date | None = None,
    client: NotionClient | None = None,
) -> dict:
    """Update the weekly Notion page with screen time metrics (same DB as vigueur)."""
    active_client = client or NotionClient()
    resolved_db_id = database_id or os.getenv("NOTION_DATABASE_ID")
    if not resolved_db_id:
        raise NotionAPIError("Missing NOTION_DATABASE_ID environment variable.")

    # Ensure the DB schema has the required columns (no-op if they already exist)
    active_client.patch_database(resolved_db_id, {
        "Temps écran (min)": {"number": {"format": "number"}},
        "Top apps": {"rich_text": {}},
    })

    week_start = _week_start(target_date)
    page = find_week_page(active_client, resolved_db_id, week_start)

    if page is None:
        page = create_week_page(active_client, resolved_db_id, week_start)
        print(f"Created Notion page for week starting {week_start.isoformat()}")
    else:
        print(f"Found existing Notion page for week starting {week_start.isoformat()}")

    screen_props = _build_screen_time_properties(metrics)
    updated = active_client.update_page(page["id"], screen_props)
    print(f"Updated Notion page {page['id']} with {len(screen_props)} screen time metrics.")
    return updated


def _build_finance_properties(metrics: dict) -> dict:
    props: dict = {}
    mapping = {
        "net_worth":     "Net Worth (€)",
        "cmb_total":     "Liquidités CMB (€)",
        "revolut_total": "Revolut (€)",
        "fortuneo_pea":  "PEA Fortuneo (€)",
        "linxea_av":     "AV Linxea (€)",
    }
    for key, notion_name in mapping.items():
        val = metrics.get(key)
        if val is not None:
            props[notion_name] = {"number": round(float(val), 2)}
    return props


def upsert_finance(
    metrics: dict,
    database_id: str | None = None,
    target_date: date | None = None,
    client: NotionClient | None = None,
) -> dict:
    """Update the weekly Notion page with finance metrics (net worth + breakdown)."""
    active_client = client or NotionClient()
    resolved_db_id = database_id or os.getenv("NOTION_DATABASE_ID")
    if not resolved_db_id:
        raise NotionAPIError("Missing NOTION_DATABASE_ID environment variable.")

    active_client.patch_database(resolved_db_id, {
        "Net Worth (€)":        {"number": {"format": "number"}},
        "Liquidités CMB (€)":   {"number": {"format": "number"}},
        "Revolut (€)":          {"number": {"format": "number"}},
        "PEA Fortuneo (€)":     {"number": {"format": "number"}},
        "AV Linxea (€)":        {"number": {"format": "number"}},
    })

    week_start = _week_start(target_date)
    page = find_week_page(active_client, resolved_db_id, week_start)

    if page is None:
        page = create_week_page(active_client, resolved_db_id, week_start)
        print(f"Created Notion page for week starting {week_start.isoformat()}")
    else:
        print(f"Found existing Notion page for week starting {week_start.isoformat()}")

    finance_props = _build_finance_properties(metrics)
    updated = active_client.update_page(page["id"], finance_props)
    print(f"Updated Notion page {page['id']} with {len(finance_props)} finance metrics.")
    return updated


def upsert_vigueur(
    metrics: dict,
    database_id: str | None = None,
    target_date: date | None = None,
    client: NotionClient | None = None,
) -> dict:
    active_client = client or NotionClient()
    resolved_db_id = database_id or os.getenv("NOTION_DATABASE_ID")
    if not resolved_db_id:
        raise NotionAPIError("Missing NOTION_DATABASE_ID environment variable.")

    # Ensure all vigueur columns exist in the DB schema (no-op if already present)
    active_client.patch_database(resolved_db_id, {
        "CTL":           {"number": {"format": "number"}},
        "ATL":           {"number": {"format": "number"}},
        "TSB":           {"number": {"format": "number"}},
        "CTL Δ S-1":     {"number": {"format": "number"}},
        "VO2max":        {"number": {"format": "number"}},
    })

    week_start = _week_start(target_date)
    page = find_week_page(active_client, resolved_db_id, week_start)

    if page is None:
        page = create_week_page(active_client, resolved_db_id, week_start)
        print(f"Created Notion page for week starting {week_start.isoformat()}")
    else:
        print(f"Found existing Notion page for week starting {week_start.isoformat()}")

    vigueur_props = _build_vigueur_properties(metrics)
    updated = active_client.update_page(page["id"], vigueur_props)
    print(f"Updated Notion page {page['id']} with {len(vigueur_props)} vigueur metrics.")
    return updated
