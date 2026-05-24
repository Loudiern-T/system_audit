from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import streamlit as st

from src.app.components import PALETTE
from src.database.connection import db_session

_ROOT = Path(__file__).resolve().parents[3]

_TABLES = [
    "semaines_audit",
    "audit_narrative",
    "habitude_logs",
    "focus_sessions",
    "vigueur_entries",
    "screen_sessions",
    "transactions",
    "soldes_comptes",
    "comptes",
    "objectifs",
    "taches",
    "bibliotheque",
    "cours_utc",
    "feedback_hebdo",
    "logs_coup_dur",
    "logs_systeme",
]


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────


def _run_cmd(cmd: str) -> tuple[bool, str]:
    try:
        result = subprocess.run(
            [sys.executable, str(_ROOT / "main.py"), cmd],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=str(_ROOT),
        )
        output = (result.stdout + result.stderr).strip()
        return result.returncode == 0, output or f"Commande `{cmd}` terminée."
    except subprocess.TimeoutExpired:
        return False, f"Timeout — `{cmd}` dépasse 2 minutes."
    except Exception as exc:
        return False, str(exc)


def _table_exists(conn, name: str) -> bool:
    return (
        conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
        is not None
    )


# ─────────────────────────────────────────────────────────────────────────────
# SECTION : SYNCHRONISATION
# ─────────────────────────────────────────────────────────────────────────────


def _render_sync() -> None:
    st.markdown("### Synchronisation des données")

    col_v, col_l, col_f = st.columns(3, gap="large")

    with col_v:
        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["blue_green"]};padding:6px 12px;">'
            f"<strong>Vigueur</strong><br>"
            f'<span style="font-size:.8rem;opacity:.7;">Intervals.icu → vigueur_entries</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("")
        if st.button("Sync Vigueur", key="sync_vigueur", use_container_width=True):
            with st.spinner("Synchronisation Intervals.icu…"):
                ok, msg = _run_cmd("vigueur")
            (st.success if ok else st.error)(msg)

    with col_l:
        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["amber"]};padding:6px 12px;">'
            f"<strong>Temps d'écran</strong><br>"
            f'<span style="font-size:.8rem;opacity:.7;">Samsung ADB → screen_sessions</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("")
        if st.button("Sync Écran", key="sync_logos", use_container_width=True):
            with st.spinner("Synchronisation ADB…"):
                ok, msg = _run_cmd("logos")
            (st.success if ok else st.error)(msg)

    with col_f:
        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["sky_blue"]};padding:6px 12px;">'
            f"<strong>Finance</strong><br>"
            f'<span style="font-size:.8rem;opacity:.7;">CSV inbox → transactions / soldes</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("")
        if st.button("Sync Finance", key="sync_finance", use_container_width=True):
            with st.spinner("Import CSV finances…"):
                ok, msg = _run_cmd("finance")
            (st.success if ok else st.error)(msg)

    st.markdown("---")
    col_score, col_init = st.columns(2, gap="large")

    with col_score:
        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["sky_blue"]};padding:6px 12px;">'
            f"<strong>Scores hebdo</strong><br>"
            f'<span style="font-size:.8rem;opacity:.7;">Recalcule le score 0-100 et le pentagone médian</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("")
        if st.button("Recalculer les scores", key="recalc_scores", use_container_width=True):
            with st.spinner("Recalcul en cours…"):
                from src.core.system_engine import trigger_cascade_week
                from src.database.connection import db_session as _db

                with _db() as conn:
                    week_ids = [
                        r["semaine_id"]
                        for r in conn.execute(
                            "SELECT DISTINCT semaine_id FROM habitude_logs WHERE semaine_id IS NOT NULL"
                        ).fetchall()
                    ]
                for wid in week_ids:
                    trigger_cascade_week(wid)
            st.success(f"{len(week_ids)} semaines recalculées — pentagone actualisé.")

    with col_init:
        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["amber"]};padding:6px 12px;">'
            f"<strong>Base de données</strong><br>"
            f'<span style="font-size:.8rem;opacity:.7;">Initialise le schéma et applique les migrations</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
        st.markdown("")
        if st.button("Initialiser / Migrer la base", key="init_db", use_container_width=True):
            with st.spinner("Initialisation SQLite…"):
                ok, msg = _run_cmd("init-db")
            (st.success if ok else st.error)(msg)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION : ÉTAT DE LA BASE
# ─────────────────────────────────────────────────────────────────────────────


def _render_db_status() -> None:
    st.markdown("### État de la base de données")

    with db_session() as conn:
        rows_info = []
        for table in _TABLES:
            if _table_exists(conn, table):
                count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                rows_info.append({"Table": table, "Lignes": count, "Statut": "OK"})
            else:
                rows_info.append({"Table": table, "Lignes": "—", "Statut": "MANQUANTE"})

    try:
        import pandas as pd

        df = pd.DataFrame(rows_info)
        st.dataframe(df, use_container_width=True, hide_index=True)
    except Exception:
        for r in rows_info:
            icon = "" if r["Statut"] == "OK" else "!"
            st.text(f"{icon} {r['Table']:<30} {str(r['Lignes']):>6}  {r['Statut']}")


# ─────────────────────────────────────────────────────────────────────────────
# SECTION : LOGS SYSTÈME
# ─────────────────────────────────────────────────────────────────────────────


def _render_logs() -> None:
    st.markdown("### Logs des synchronisations")

    with db_session() as conn:
        if not _table_exists(conn, "logs_systeme"):
            st.caption("Table `logs_systeme` non encore créée.")
            return
        rows = conn.execute("""
            SELECT timestamp, type_sync, source, statut, message
            FROM logs_systeme ORDER BY timestamp DESC LIMIT 20
        """).fetchall()

    if not rows:
        st.caption("Aucun log système enregistré.")
        return

    try:
        import pandas as pd

        df = pd.DataFrame([dict(r) for r in rows]).rename(
            columns={
                "timestamp": "Horodatage",
                "type_sync": "Type",
                "source": "Source",
                "statut": "Statut",
                "message": "Message",
            }
        )
        st.dataframe(df, use_container_width=True, hide_index=True)
    except Exception:
        for r in rows:
            st.text(f"{r['timestamp']} [{r['type_sync']}] {r['statut']} — {r['message'] or ''}")


# ─────────────────────────────────────────────────────────────────────────────
# SECTION : REQUÊTE SQL LIBRE
# ─────────────────────────────────────────────────────────────────────────────


def _render_query_tool() -> None:
    st.markdown("### Requête SQL de débogage")
    st.caption("Accès direct en lecture à la base SQLite locale. SELECT uniquement.")

    query = st.text_area(
        "Requête SQL",
        value="SELECT * FROM semaines_audit ORDER BY week_start DESC LIMIT 5",
        height=80,
        key="sql_query",
    )

    if st.button("Exécuter", key="run_query"):
        q = query.strip()
        # Refuser les requêtes non-SELECT pour protéger la base
        if not q.upper().startswith("SELECT"):
            st.error("Seules les requêtes SELECT sont autorisées dans cet outil.")
        else:
            try:
                with db_session() as conn:
                    rows = conn.execute(q).fetchall()
                if rows:
                    import pandas as pd

                    st.dataframe(
                        pd.DataFrame([dict(r) for r in rows]),
                        use_container_width=True,
                        hide_index=True,
                    )
                    st.caption(f"{len(rows)} ligne(s) retournée(s).")
                else:
                    st.info("Aucun résultat.")
            except Exception as exc:
                st.error(f"Erreur SQL : {exc}")


# ─────────────────────────────────────────────────────────────────────────────
# RENDU PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────


def render() -> None:
    st.header("SYSTEME — Synchronisation & Débogage")

    tab_sync, tab_db, tab_logs, tab_sql = st.tabs(
        ["Synchronisation", "Base de données", "Logs", "SQL"]
    )

    with tab_sync:
        _render_sync()

    with tab_db:
        _render_db_status()

    with tab_logs:
        _render_logs()

    with tab_sql:
        _render_query_tool()
