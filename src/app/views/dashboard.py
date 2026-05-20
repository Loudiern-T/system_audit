from __future__ import annotations

import json

import streamlit as st

from src.database.connection import db_session


def render(current_week: dict | None) -> None:
    st.header("Vue d'Ensemble Hebdomadaire — Le Pentagone")

    if not current_week:
        st.warning("Aucune semaine d'audit active. Enregistrez un log pour initialiser.")
        return

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Deep Focus", f"{current_week['deep_focus_min'] or 0:.0f} min")
    col2.metric("Récup (8-9h)", f"{current_week['nuits_bonne_recup'] or 0} / 7j")
    col3.metric("Sport", f"{current_week['sessions_sport'] or 0} sessions")
    col4.metric("VO2max", f"{current_week['vo2max'] or '—'}")
    col5.metric("Capital", f"{current_week['capital_eur'] or 0:,.0f} €")

    st.markdown("---")

    # Habitudes hebdo depuis la vue
    with db_session() as conn:
        hab = conn.execute(
            "SELECT * FROM v_habitudes_hebdo WHERE id = ?", (current_week["id"],)
        ).fetchone()

    if hab and hab["jours_loggues"]:
        pct = hab["taux_global_pct"] or 0
        st.markdown(f"**Taux d'adhésion hebdo :** {pct:.0f}%")
        st.progress(int(pct))
    else:
        st.info("Aucun log d'habitude cette semaine.")

    # Alertes
    st.markdown("### Alertes Système")
    alertes_raw = current_week["alertes_json"]
    if alertes_raw:
        try:
            alertes = json.loads(alertes_raw)
            for a in alertes:
                st.warning(a)
        except (ValueError, TypeError):
            st.warning(alertes_raw)
    else:
        friction = current_week["friction_score"] or 0
        if friction >= 6:
            st.error(f"Score de friction élevé ({friction}/8) — revoir les priorités.")
        elif friction >= 3:
            st.warning(f"Score de friction modéré ({friction}/8) — surveiller.")
        else:
            st.success("Intégrité système OK. Aucun signal de dérive détecté.")
