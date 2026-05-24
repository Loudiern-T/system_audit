"""Import Notion → SQLite npt_personnes + npt_notes.

Usage:
    python scripts/import_notion_npt.py

Comportement :
- Les personnes (prenom+nom) sont upsertées (créées si absentes, ignorées sinon).
- Les notes source='notion' sont supprimées puis réimportées à chaque exécution.
- Les notes source='manual' (saisies dans l'UI) ne sont jamais touchées.
"""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.collectors.notion_api import NotionClient
from src.database.connection import db_session, init_db

_ROOT = Path(__file__).resolve().parents[1]
_NOTES_DB_ID = "29fde0b60f8680de90fbd56cf5f64951"
_DATE_RE = re.compile(r"^\[(\d{2}/\d{2}/\d{4})\]\s*")


def _parse_blocks(blocks: list[dict]) -> list[tuple[str | None, str]]:
    """Convert Notion blocks to (date_iso | None, text) pairs."""
    entries: list[tuple[str | None, str]] = []
    for b in blocks:
        bt = b.get("type", "")
        rich = b.get(bt, {}).get("rich_text", [])
        text = "".join(seg.get("text", {}).get("content", "") for seg in rich).strip()
        if not text:
            continue
        m = _DATE_RE.match(text)
        date_iso: str | None = None
        if m:
            d_str = m.group(1)
            try:
                d = date(int(d_str[6:]), int(d_str[3:5]), int(d_str[:2]))
                date_iso = d.isoformat()
            except ValueError:
                pass
            text = _DATE_RE.sub("", text).strip()
        if text:
            entries.append((date_iso, text))
    return entries


def _parse_person(page: dict) -> dict:
    props = page.get("properties", {})
    prenom = ""
    title_list = props.get("PRENOM", {}).get("title", [])
    if title_list:
        prenom = title_list[0].get("text", {}).get("content", "")
    nom = ""
    rt = props.get("NOM", {}).get("rich_text", [])
    if rt:
        nom = rt[0].get("text", {}).get("content", "")
    liens = ",".join(o["name"] for o in props.get("Lien avec moi", {}).get("multi_select", []))
    proximite_raw = props.get("Proximité psychique", {}).get("number")
    proximite = round(proximite_raw * 100) if proximite_raw is not None else None
    etat = (props.get("Etat de la personne", {}).get("status") or {}).get(
        "name", "En vie et proche"
    )
    return {
        "notion_id": page["id"],
        "prenom": prenom,
        "nom": nom,
        "liens": liens,
        "etat": etat,
        "proximite": proximite,
    }


def main() -> None:
    init_db()
    client = NotionClient(env_path=_ROOT / ".env")

    print("Récupération des personnes depuis Notion…")
    pages = client.query_database(_NOTES_DB_ID)
    print(f"  {len(pages)} personnes trouvées.\n")

    for page in pages:
        p = _parse_person(page)
        if not p["prenom"]:
            continue

        # ── Upsert personne ──────────────────────────────────────────────────
        with db_session() as conn:
            existing = conn.execute(
                "SELECT id FROM npt_personnes WHERE prenom=? AND nom=?",
                (p["prenom"], p["nom"]),
            ).fetchone()

            if existing:
                person_id = existing["id"]
                # Mise à jour des métadonnées (etat, proximite, liens peuvent changer dans Notion)
                conn.execute(
                    "UPDATE npt_personnes SET liens=?, etat=?, proximite=?, updated_at=datetime('now') WHERE id=?",
                    (p["liens"], p["etat"], p["proximite"], person_id),
                )
                print(f"  {p['prenom']} {p['nom']} — mis à jour (id={person_id}).")
            else:
                cur = conn.execute(
                    "INSERT INTO npt_personnes (prenom, nom, liens, etat, proximite) VALUES (?,?,?,?,?)",
                    (p["prenom"], p["nom"], p["liens"], p["etat"], p["proximite"]),
                )
                person_id = cur.lastrowid
                print(f"  {p['prenom']} {p['nom']} — créé (id={person_id}).")

        # ── Réimport notes Notion (écrase source='notion', préserve 'manual') ─
        blocks = client.get_page_blocks(p["notion_id"])
        entries = _parse_blocks(blocks)

        with db_session() as conn:
            deleted = conn.execute(
                "DELETE FROM npt_notes WHERE personne_id=? AND source='notion'",
                (person_id,),
            ).rowcount
            for date_iso, contenu in entries:
                conn.execute(
                    "INSERT INTO npt_notes (personne_id, date_note, contenu, source) VALUES (?,?,?,'notion')",
                    (person_id, date_iso, contenu),
                )

        manual_count = 0
        with db_session() as conn:
            manual_count = conn.execute(
                "SELECT COUNT(*) FROM npt_notes WHERE personne_id=? AND source='manual'",
                (person_id,),
            ).fetchone()[0]

        print(
            f"    {deleted} note(s) Notion supprimée(s), {len(entries)} réimportée(s). "
            f"{manual_count} note(s) manuelle(s) conservée(s)."
        )

    print("\nImport terminé.")


if __name__ == "__main__":
    main()
