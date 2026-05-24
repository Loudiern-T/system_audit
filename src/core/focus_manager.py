from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from src.core.system_engine import get_or_create_week_id, trigger_cascade_week
from src.database.connection import db_session

_TZ = ZoneInfo("Europe/Paris")


def start_focus_session(channel: str = "local") -> tuple[bool, str]:
    """Démarre une session de deep work si aucune n'est déjà active. Règle R6."""
    now = datetime.now(_TZ)
    date_session = now.strftime("%Y-%m-%d")
    heure_debut = now.strftime("%H:%M")
    week_id = get_or_create_week_id(date_session)

    with db_session() as conn:
        active = conn.execute("SELECT id FROM focus_sessions WHERE heure_fin IS NULL").fetchone()
        if active:
            return False, "Une session est déjà en cours."

        max_row = conn.execute(
            "SELECT COALESCE(MAX(numero_session), 0) AS m FROM focus_sessions"
        ).fetchone()
        next_num = max_row["m"] + 1

        conn.execute(
            """INSERT INTO focus_sessions
               (numero_session, date_session, heure_debut, channel, source, semaine_id)
               VALUES (?, ?, ?, ?, 'local_cli', ?)""",
            (next_num, date_session, heure_debut, channel, week_id),
        )
    return True, f"Session #{next_num} démarrée à {heure_debut}."


def stop_focus_session() -> tuple[bool, str]:
    """Ferme la session active, calcule la durée et déclenche la cascade."""
    now = datetime.now(_TZ)
    heure_fin = now.strftime("%H:%M")

    with db_session() as conn:
        active = conn.execute(
            "SELECT id, heure_debut, semaine_id FROM focus_sessions WHERE heure_fin IS NULL"
        ).fetchone()
        if not active:
            return False, "Aucune session active à arrêter."

        fmt = "%H:%M"
        delta = datetime.strptime(heure_fin, fmt) - datetime.strptime(active["heure_debut"], fmt)
        duree_min = max(round(delta.seconds / 60.0, 1), 1.0)

        conn.execute(
            "UPDATE focus_sessions SET heure_fin = ?, duree_min = ? WHERE id = ?",
            (heure_fin, duree_min, active["id"]),
        )
        week_id = active["semaine_id"]

    trigger_cascade_week(week_id)
    return True, f"Session arrêtée. Durée : {duree_min} min."


def get_active_session() -> dict | None:
    """Retourne la session en cours ou None."""
    with db_session() as conn:
        row = conn.execute("SELECT * FROM focus_sessions WHERE heure_fin IS NULL").fetchone()
    return dict(row) if row else None


def get_week_sessions(week_id: int) -> list[dict]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM focus_sessions WHERE semaine_id = ? ORDER BY date_session, heure_debut",
            (week_id,),
        ).fetchall()
    return [dict(r) for r in rows]
