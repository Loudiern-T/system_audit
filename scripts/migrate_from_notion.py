#!/usr/bin/env python3
"""
Migration Notion → SQLite — DynaStasie
Ordre d'exécution : Journal de Bord → Productivité WRK v.2 → Tracker d'habitudes
Idempotent : re-lancer ne crée pas de doublons (ON CONFLICT / UPDATE).
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import requests

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    for raw in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line and "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

from src.database.connection import db_session, init_db

NOTION_KEY = os.getenv("NOTION_API_KEY")
if not NOTION_KEY:
    sys.exit("[ERREUR] NOTION_API_KEY manquant dans .env")

HEADERS = {
    "Authorization": f"Bearer {NOTION_KEY}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
}

DB_IDS = {
    # REST API IDs (UUID format from Notion page URLs — diffèrent des collection IDs MCP)
    "journal":   os.getenv("NOTION_DATABASE_ID", "2bbde0b6-0f86-80e0-bf5b-fcdb178bf800"),
    # Ces deux DBs nécessitent que l'intégration "system_audit" soit ajoutée manuellement
    # dans Notion > base de données > "..." > Connexions > system_audit
    "wrk":       "27dde0b6-0f86-8181-8715-cf45e60504a4",
    "habitudes": "27dde0b6-0f86-8121-905a-cf22bbb40772",
}


# ─────────────────────────────────────────────────────────────────
# Pagination Notion
# ─────────────────────────────────────────────────────────────────
def query_all(database_id: str, filter_body: dict | None = None) -> list[dict]:
    results: list[dict] = []
    body: dict = {"page_size": 100}
    if filter_body:
        body["filter"] = filter_body
    while True:
        resp = requests.post(
            f"https://api.notion.com/v1/databases/{database_id}/query",
            headers=HEADERS,
            json=body,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        results.extend(data.get("results", []))
        if not data.get("has_more"):
            break
        body["start_cursor"] = data["next_cursor"]
    return results


# ─────────────────────────────────────────────────────────────────
# Extracteurs de propriétés Notion REST API
# ─────────────────────────────────────────────────────────────────
def _num(props: dict, key: str) -> float | None:
    p = props.get(key)
    return p["number"] if p and p.get("type") == "number" and p["number"] is not None else None


def _date(props: dict, key: str) -> str | None:
    p = props.get(key)
    if p and p.get("type") == "date" and p.get("date"):
        return p["date"]["start"]
    return None


def _title(props: dict, key: str) -> str | None:
    p = props.get(key)
    if p and p.get("type") == "title" and p.get("title"):
        return "".join(t.get("plain_text", "") for t in p["title"])
    return None


def _text(props: dict, key: str) -> str | None:
    p = props.get(key)
    if p and p.get("type") == "rich_text" and p.get("rich_text"):
        return "".join(t.get("plain_text", "") for t in p["rich_text"])
    return None


def _checkbox(props: dict, key: str) -> int:
    p = props.get(key)
    return 1 if (p and p.get("type") == "checkbox" and p["checkbox"]) else 0


def _select(props: dict, key: str) -> str | None:
    p = props.get(key)
    if p and p.get("type") == "select" and p.get("select"):
        return p["select"]["name"]
    return None


def _multi_select(props: dict, key: str) -> str | None:
    p = props.get(key)
    if p and p.get("type") == "multi_select" and p["multi_select"]:
        return json.dumps([o["name"] for o in p["multi_select"]], ensure_ascii=False)
    return None


def _rollup_num(props: dict, key: str) -> float | None:
    p = props.get(key)
    if p and p.get("type") == "rollup":
        r = p["rollup"]
        if r.get("type") == "number" and r["number"] is not None:
            return r["number"]
    return None


def _relation_ids(props: dict, key: str) -> list[str]:
    p = props.get(key)
    if p and p.get("type") == "relation":
        return [r["id"].replace("-", "") for r in p["relation"]]
    return []


# ─────────────────────────────────────────────────────────────────
# 1. Journal de Bord → semaines_audit
# ─────────────────────────────────────────────────────────────────
def migrate_journal() -> dict[str, int]:
    """
    Retourne {notion_page_id_sans_tirets: sqlite_semaine_id}.
    Utilisé pour résoudre les relations dans les autres tables.
    """
    print("\n[1/3] Migration Journal de Bord → semaines_audit …")
    pages = query_all(DB_IDS["journal"])
    print(f"      {len(pages)} semaines trouvées dans Notion.")

    notion_to_sqlite: dict[str, int] = {}
    inserted, updated = 0, 0

    for page in pages:
        page_id = page["id"].replace("-", "")
        props = page["properties"]

        week_start = _date(props, "Date")
        if not week_start:
            continue  # page sans date = entrée vide/brouillon

        # Normaliser au lundi (au cas où)
        from datetime import datetime, timedelta
        d = datetime.strptime(week_start, "%Y-%m-%d")
        week_start = (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")

        week_label = _title(props, "Name") or f"Audit {week_start}"
        deep_focus  = _rollup_num(props, "Deep focus (Min)")
        nuits_recup = _rollup_num(props, "Bonne récup - 8-9h (Nuits)")
        sessions_lecture = _rollup_num(props, "Lecture 10 min (Sessions)")
        sessions_sport   = _rollup_num(props, "Sport/marche - 45min  (Séances)")
        sessions_jeune   = _rollup_num(props, "Jeûne réveil/couché -1h")

        row = (
            week_start, week_label,
            _num(props, "CTL"), _num(props, "ATL"), _num(props, "TSB"),
            _num(props, "TSS"), _num(props, "CTL Δ S-1"),
            _num(props, "VO2max"), _num(props, "Distance (km)"), _num(props, "Temps (min)"),
            _num(props, "Temps écran (min)"), _text(props, "Top apps"),
            _num(props, "Capital (€)"),
            _checkbox(props, "Investissement PEA"),
            _checkbox(props, "AV Fonds euros"),
            _checkbox(props, "AV UC diversifiés"),
            _select(props, "Social"),
            _multi_select(props, "Pivot"),
            deep_focus,
            int(nuits_recup) if nuits_recup is not None else None,
            int(sessions_lecture) if sessions_lecture is not None else None,
            int(sessions_sport) if sessions_sport is not None else None,
            int(sessions_jeune) if sessions_jeune is not None else None,
            page_id,
        )

        with db_session() as conn:
            existing = conn.execute(
                "SELECT id FROM semaines_audit WHERE week_start = ?", (week_start,)
            ).fetchone()

            if existing:
                conn.execute("""
                    UPDATE semaines_audit SET
                        week_label=?, ctl=?, atl=?, tsb=?, tss=?, ctl_delta=?,
                        vo2max=?, distance_km=?, temps_sport_min=?,
                        screen_time_min=?, top_apps_text=?,
                        capital_eur=?, investissement_pea=?, av_fonds_euros=?, av_uc_diversifies=?,
                        social=?, pivot=?,
                        deep_focus_min=?, nuits_bonne_recup=?,
                        sessions_lecture=?, sessions_sport=?, sessions_jeune=?,
                        notion_page_id=?,
                        updated_at=datetime('now')
                    WHERE week_start=?""",
                    row[1:] + (week_start,),
                )
                sqlite_id = existing["id"]
                updated += 1
            else:
                cur = conn.execute("""
                    INSERT INTO semaines_audit
                    (week_start, week_label, ctl, atl, tsb, tss, ctl_delta,
                     vo2max, distance_km, temps_sport_min,
                     screen_time_min, top_apps_text,
                     capital_eur, investissement_pea, av_fonds_euros, av_uc_diversifies,
                     social, pivot,
                     deep_focus_min, nuits_bonne_recup,
                     sessions_lecture, sessions_sport, sessions_jeune,
                     notion_page_id)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    row,
                )
                sqlite_id = cur.lastrowid
                inserted += 1

        notion_to_sqlite[page_id] = sqlite_id

    print(f"      ✓ {inserted} insérées, {updated} mises à jour.")
    return notion_to_sqlite


# ─────────────────────────────────────────────────────────────────
# 2. Productivité WRK v.2 → focus_sessions
# ─────────────────────────────────────────────────────────────────
def migrate_wrk(notion_to_sqlite: dict[str, int]) -> None:
    print("\n[2/3] Migration Productivité WRK v.2 → focus_sessions …")
    try:
        pages = query_all(DB_IDS["wrk"])
    except requests.HTTPError as e:
        if "404" in str(e):
            print("      [SKIP] Base non accessible — voir instructions en bas pour activer l'accès.")
            return
        raise
    print(f"      {len(pages)} sessions trouvées dans Notion.")

    inserted, skipped = 0, 0

    for page in pages:
        props = page["properties"]

        date_session = _date(props, "Date")
        if not date_session:
            skipped += 1
            continue

        heure_debut = _text(props, "Heure début")
        if not heure_debut:
            skipped += 1
            continue

        # Extraire le numéro de session ("Session 49355" → 49355)
        raw_num = _title(props, "Numéro de session") or ""
        m = re.search(r"\d+", raw_num)
        numero = int(m.group()) if m else None

        heure_fin = _text(props, "Heure fin")
        # Notion stocke la durée en secondes → convertir en minutes
        duree_sec = _num(props, "Durée")
        duree_min = round(duree_sec / 60.0, 1) if duree_sec else None
        # heures_manuelles est en heures (override manuel Discord)
        heures_manuelles = _num(props, "Heures (entrée manuelle)")
        channel = _text(props, "Channel") or "discord"

        # Résoudre le semaine_id via la relation
        semaine_ids = _relation_ids(props, "Semaine de revue")
        semaine_id = None
        for sid in semaine_ids:
            if sid in notion_to_sqlite:
                semaine_id = notion_to_sqlite[sid]
                break
        # Fallback : dériver la semaine depuis la date de la session
        if semaine_id is None:
            from src.core.system_engine import get_or_create_week_id
            semaine_id = get_or_create_week_id(date_session)

        with db_session() as conn:
            try:
                conn.execute("""
                    INSERT INTO focus_sessions
                    (numero_session, date_session, heure_debut, heure_fin,
                     duree_min, heures_manuelles, channel, source, semaine_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'discord_wrk', ?)
                    ON CONFLICT(date_session, heure_debut, source) DO UPDATE SET
                        heure_fin=excluded.heure_fin,
                        duree_min=excluded.duree_min,
                        heures_manuelles=excluded.heures_manuelles,
                        channel=excluded.channel,
                        semaine_id=excluded.semaine_id""",
                    (numero, date_session, heure_debut, heure_fin,
                     duree_min, heures_manuelles, channel, semaine_id),
                )
                inserted += 1
            except Exception as exc:
                print(f"      [WARN] session {raw_num} ignorée : {exc}")
                skipped += 1

    print(f"      ✓ {inserted} sessions insérées/mises à jour, {skipped} ignorées.")


# ─────────────────────────────────────────────────────────────────
# 3. Tracker d'habitudes → habitude_logs
# ─────────────────────────────────────────────────────────────────
def migrate_habitudes(notion_to_sqlite: dict[str, int]) -> None:
    print("\n[3/3] Migration Tracker d'habitudes → habitude_logs …")
    try:
        pages = query_all(DB_IDS["habitudes"])
    except requests.HTTPError as e:
        if "404" in str(e):
            print("      [SKIP] Base non accessible — voir instructions en bas pour activer l'accès.")
            return
        raise
    print(f"      {len(pages)} jours trouvés dans Notion.")

    inserted, skipped = 0, 0

    for page in pages:
        props = page["properties"]

        # La propriété Date n'est jamais renseignée dans ce workspace →
        # fallback sur created_time (date de création de la page Notion)
        date_log = _date(props, "Date") or page.get("created_time", "")[:10]
        if not date_log or len(date_log) < 10:
            skipped += 1
            continue

        jour_label = _text(props, "Jour ") or _title(props, ".") or ""
        bonne_recup = _checkbox(props, "Bonne récup -8-9h")
        deep_focus  = _checkbox(props, "Deep Focus - 90min")
        lecture     = _checkbox(props, "Lecture- 10min")
        sport       = _checkbox(props, "Sport / Marche -45min")
        jeune       = _checkbox(props, "Jeûne réveil/couché -1h")
        status      = _select(props, "Status")

        # Résoudre semaine_id via la relation Revue hebdo
        semaine_ids = _relation_ids(props, "Revue hebdo")
        semaine_id = None
        for sid in semaine_ids:
            if sid in notion_to_sqlite:
                semaine_id = notion_to_sqlite[sid]
                break
        if semaine_id is None:
            from src.core.system_engine import get_or_create_week_id
            semaine_id = get_or_create_week_id(date_log)

        with db_session() as conn:
            conn.execute("""
                INSERT INTO habitude_logs
                (date_log, jour_label, semaine_id,
                 bonne_recup_8h9h, deep_focus_90min, lecture_10min,
                 sport_marche_45min, jeune_intermittent, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(date_log) DO UPDATE SET
                    jour_label=excluded.jour_label,
                    semaine_id=excluded.semaine_id,
                    bonne_recup_8h9h=excluded.bonne_recup_8h9h,
                    deep_focus_90min=excluded.deep_focus_90min,
                    lecture_10min=excluded.lecture_10min,
                    sport_marche_45min=excluded.sport_marche_45min,
                    jeune_intermittent=excluded.jeune_intermittent,
                    status=excluded.status""",
                (date_log, jour_label, semaine_id,
                 bonne_recup, deep_focus, lecture, sport, jeune, status),
            )
            inserted += 1

    print(f"      ✓ {inserted} jours insérés/mis à jour, {skipped} ignorés.")


# ─────────────────────────────────────────────────────────────────
# Rapport final
# ─────────────────────────────────────────────────────────────────
def print_summary() -> None:
    print("\n" + "─" * 60)
    print("RÉSUMÉ DE LA MIGRATION")
    print("─" * 60)
    with db_session() as conn:
        for table in ["semaines_audit", "focus_sessions", "habitude_logs"]:
            n = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()["c"]
            print(f"  {table:<25} {n:>4} lignes")

        # Plage de dates
        dates = conn.execute(
            "SELECT MIN(week_start) AS debut, MAX(week_start) AS fin FROM semaines_audit"
        ).fetchone()
        if dates["debut"]:
            print(f"\n  Couverture : {dates['debut']} → {dates['fin']}")

        # Vérif rollups vs focus_sessions
        pivot = conn.execute("""
            SELECT sa.week_start,
                   sa.deep_focus_min AS rollup_notion,
                   ROUND(COALESCE(df.minutes_totales,0),1) AS calc_local
            FROM semaines_audit sa
            LEFT JOIN v_deep_focus_hebdo df ON df.semaine_id = sa.id
            ORDER BY sa.week_start DESC LIMIT 5""").fetchall()
        if pivot:
            print("\n  Focus local vs rollup Notion (5 dernières semaines) :")
            print(f"  {'Semaine':<12} {'Notion(min)':>12} {'Local(min)':>12}")
            for r in pivot:
                print(f"  {r['week_start']:<12} {r['rollup_notion'] or 0:>12.1f} {r['calc_local']:>12.1f}")
    print("─" * 60)


if __name__ == "__main__":
    print("=" * 60)
    print("DynaStasie — Migration Notion → SQLite")
    print("=" * 60)

    init_db()
    notion_map = migrate_journal()
    migrate_wrk(notion_map)
    migrate_habitudes(notion_map)
    print_summary()
    print("\nMigration terminée. Lancez : sqlite_web db/dynastasie.db --port 8080")

    with db_session() as conn:
        skipped = conn.execute(
            "SELECT COUNT(*) AS c FROM focus_sessions"
        ).fetchone()["c"]
        if skipped == 0:
            print("""
─────────────────────────────────────────────────────────────
Pour migrer WRK v.2 et Tracker d'habitudes (sessions individuelles) :

1. Dans Notion, ouvrez la base "Productivité WRK v.2"
2. Cliquez sur "..." (menu) → "Connexions" → ajoutez "system_audit"
3. Répétez pour la base "Tracker d'habitudes"
4. Relancez ce script : python3 scripts/migrate_from_notion.py
─────────────────────────────────────────────────────────────
Note : semaines_audit contient déjà les rollups Notion (deep_focus_min,
sessions_sport, etc.) calculés par Notion — les données hebdo sont complètes.
""")
