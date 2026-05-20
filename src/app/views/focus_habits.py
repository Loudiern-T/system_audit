from __future__ import annotations

import datetime

import streamlit as st

from src.core.focus_manager import (
    get_active_session,
    get_week_sessions,
    start_focus_session,
    stop_focus_session,
)
from src.core.habit_manager import get_week_habits, upsert_habit_log
from src.core.system_engine import get_or_create_week_id
from src.database.connection import db_session

_RANK_COLOR = {"S": "#1A1A2E", "A": "#2E6B3E", "B": "#4A7A9B", "C": "#9B6B2E", "D": "#9B2E2E"}
_RANK_LABEL = {"S": "S — Parfait", "A": "A — Excellent", "B": "B — Bien", "C": "C — Passable", "D": "D — À retravailler"}


def _load_day_log(date_str: str) -> dict | None:
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM habitude_logs WHERE date_log = ?", (date_str,)
        ).fetchone()
    return dict(row) if row else None


def _day_rank(date_str: str) -> str | None:
    with db_session() as conn:
        row = conn.execute(
            "SELECT rank FROM v_progression_quotidienne WHERE date_log = ?", (date_str,)
        ).fetchone()
    return row["rank"] if row else None


def _focus_chart(week_id: int) -> None:
    """Bar chart : durée des sessions focus des 4 dernières semaines."""
    try:
        import pandas as pd
        import plotly.express as px
    except ImportError:
        return

    with db_session() as conn:
        rows = conn.execute("""
            SELECT fs.date_session, SUM(COALESCE(fs.heures_manuelles * 60, fs.duree_min)) AS total_min
            FROM focus_sessions fs
            JOIN semaines_audit sa ON fs.semaine_id = sa.id
            WHERE sa.week_start >= date((SELECT MAX(week_start) FROM semaines_audit), '-27 days')
            GROUP BY fs.date_session
            ORDER BY fs.date_session
        """).fetchall()

    if not rows:
        return

    df = pd.DataFrame([dict(r) for r in rows])
    fig = px.bar(
        df, x="date_session", y="total_min",
        labels={"date_session": "Date", "total_min": "Durée (min)"},
        title="Sessions Focus — 4 dernières semaines",
        color_discrete_sequence=["#1A1A2E"],
    )
    fig.update_layout(height=220, margin=dict(l=0, r=0, t=40, b=0))
    st.plotly_chart(fig, use_container_width=True)


def render(current_week: dict | None) -> None:
    st.header("Focus & Habitudes")

    col_timer, col_habits = st.columns(2)

    # ── Timer Focus ──────────────────────────────────────────────────────────
    with col_timer:
        st.subheader("Chrono Focus")
        active = get_active_session()

        if active:
            st.warning(f"Session active depuis {active['heure_debut']}")
            if st.button("Arrêter la session", key="stop_focus"):
                ok, msg = stop_focus_session()
                st.toast(msg)
                st.rerun()
        else:
            channel = st.text_input("Tag de session", value="code_local", key="channel_input")
            if st.button("Démarrer une session Focus", key="start_focus"):
                ok, msg = start_focus_session(channel=channel)
                st.toast(msg)
                st.rerun()

        if current_week:
            sessions = get_week_sessions(current_week["id"])
            if sessions:
                total_min = sum(s["duree_min"] or 0 for s in sessions)
                st.metric("Total semaine", f"{total_min:.0f} min")
                with st.expander(f"{len(sessions)} session(s)"):
                    for s in sessions:
                        dur = f"{s['duree_min']:.0f} min" if s["duree_min"] else "en cours"
                        st.write(f"{s['date_session']} {s['heure_debut']} → {s['heure_fin'] or '…'} ({dur})")

        if current_week:
            _focus_chart(current_week["id"])

    # ── Tracker d'habitudes ───────────────────────────────────────────────────
    with col_habits:
        st.subheader("Log Quotidien")
        date_pick = st.date_input("Jour", datetime.date.today(), key="habit_date")
        date_str = date_pick.strftime("%Y-%m-%d")

        # Rang du jour (si déjà loggué)
        rank = _day_rank(date_str)
        if rank:
            color = _RANK_COLOR.get(rank, "#666")
            label = _RANK_LABEL.get(rank, rank)
            st.markdown(
                f'<span style="background:{color};color:white;padding:3px 12px;'
                f'border-radius:16px;font-size:.85rem;font-weight:700;">{label}</span>',
                unsafe_allow_html=True,
            )
            st.markdown("")

        # Pré-remplissage depuis la base
        existing = _load_day_log(date_str)
        pre = {
            "recup":   bool(existing and existing["bonne_recup_8h9h"]),
            "focus":   bool(existing and existing["deep_focus_90min"]),
            "lecture": bool(existing and existing["lecture_10min"]),
            "sport":   bool(existing and existing["sport_marche_45min"]),
            "jeune":   bool(existing and existing["jeune_intermittent"]),
            "note":    (existing or {}).get("note_libre") or "",
        }

        # Initialiser session_state uniquement si la date change
        _key = f"habit_date_loaded_{date_str}"
        if _key not in st.session_state:
            st.session_state[_key] = True
            st.session_state["h_recup"]   = pre["recup"]
            st.session_state["h_focus"]   = pre["focus"]
            st.session_state["h_lecture"] = pre["lecture"]
            st.session_state["h_sport"]   = pre["sport"]
            st.session_state["h_jeune"]   = pre["jeune"]

        with st.form("habit_form"):
            r1 = st.checkbox("Sommeil Récupération (8-9h)",     value=st.session_state.get("h_recup",   False), key="h_recup_f")
            r2 = st.checkbox("Deep Focus déclaratif (≥ 90 min)", value=st.session_state.get("h_focus",   False), key="h_focus_f")
            r3 = st.checkbox("Lecture Stratégique (≥ 10 min)",  value=st.session_state.get("h_lecture", False), key="h_lecture_f")
            r4 = st.checkbox("Sport / Marche (≥ 45 min)",       value=st.session_state.get("h_sport",   False), key="h_sport_f")
            r5 = st.checkbox("Jeûne intermittent",               value=st.session_state.get("h_jeune",   False), key="h_jeune_f")
            note = st.text_input("Note libre (optionnel)", value=pre["note"], key="h_note")
            submitted = st.form_submit_button("Enregistrer")

        if submitted:
            upsert_habit_log(
                date_str,
                bonne_recup=r1, deep_focus=r2, lecture=r3,
                sport=r4, jeune=r5, note=note or None,
            )
            # Reset du cache pour le jour modifié
            st.session_state.pop(_key, None)
            st.success(f"Log du {date_str} sauvegardé.")
            st.rerun()

    # ── Historique habitudes de la semaine ────────────────────────────────────
    if current_week:
        st.markdown("---")
        habits = get_week_habits(current_week["id"])
        if habits:
            try:
                import pandas as pd
                df = pd.DataFrame(habits)
                df["rang"] = df["date_log"].apply(lambda d: _day_rank(d) or "—")
                df = df[["date_log", "rang", "bonne_recup_8h9h", "deep_focus_90min",
                          "lecture_10min", "sport_marche_45min", "jeune_intermittent"]]
                df.columns = ["Date", "Rang", "Récup", "Focus", "Lecture", "Sport", "Jeûne"]
                st.dataframe(df, use_container_width=True, hide_index=True)
            except Exception:
                for h in habits:
                    st.text(f"{h['date_log']} — récup:{h['bonne_recup_8h9h']} focus:{h['deep_focus_90min']} lecture:{h['lecture_10min']} sport:{h['sport_marche_45min']} jeûne:{h['jeune_intermittent']}")
