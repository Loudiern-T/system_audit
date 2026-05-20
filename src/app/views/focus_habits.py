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

    # ── Tracker d'habitudes ───────────────────────────────────────────────────
    with col_habits:
        st.subheader("Log Quotidien")
        date_pick = st.date_input("Jour", datetime.date.today(), key="habit_date")
        date_str = date_pick.strftime("%Y-%m-%d")

        # Charger valeurs existantes pour pré-cocher
        with st.form("habit_form"):
            r1 = st.checkbox("Sommeil Récupération (8-9h)", key="h_recup")
            r2 = st.checkbox("Deep Focus déclaratif (≥ 90 min)", key="h_focus")
            r3 = st.checkbox("Lecture Stratégique (≥ 10 min)", key="h_lecture")
            r4 = st.checkbox("Sport / Marche (≥ 45 min)", key="h_sport")
            r5 = st.checkbox("Jeûne intermittent", key="h_jeune")
            note = st.text_input("Note libre (optionnel)", key="h_note")
            submitted = st.form_submit_button("Enregistrer")

        if submitted:
            upsert_habit_log(
                date_str,
                bonne_recup=r1, deep_focus=r2, lecture=r3,
                sport=r4, jeune=r5, note=note or None,
            )
            st.success(f"Log du {date_str} sauvegardé.")
            st.rerun()

    # ── Historique habitudes de la semaine ────────────────────────────────────
    if current_week:
        st.markdown("---")
        habits = get_week_habits(current_week["id"])
        if habits:
            try:
                import pandas as pd
                df = pd.DataFrame(habits)[
                    ["date_log", "bonne_recup_8h9h", "deep_focus_90min",
                     "lecture_10min", "sport_marche_45min", "jeune_intermittent"]
                ]
                df.columns = ["Date", "Récup", "Focus", "Lecture", "Sport", "Jeûne"]
                st.dataframe(df, use_container_width=True)
            except ImportError:
                for h in habits:
                    st.write(h)
