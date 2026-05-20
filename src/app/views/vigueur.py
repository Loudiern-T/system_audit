from __future__ import annotations

import streamlit as st

from src.database.connection import db_session


def render() -> None:
    st.header("Vigueur — Charge d'Entraînement & Forme")

    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM v_vigueur_hebdo ORDER BY week_start DESC LIMIT 26"
        ).fetchall()

    if not rows:
        st.info("Aucune donnée Intervals.icu synchronisée. Lancez `python -m bots.vigueur_bot`.")
        return

    try:
        import pandas as pd
        import plotly.express as px
    except ImportError:
        st.error("pandas et plotly requis : `pip install pandas plotly`")
        return

    df = pd.DataFrame([dict(r) for r in rows]).sort_values("week_start")

    # Courbe CTL / ATL / TSB
    metrics_cols = [c for c in ["ctl_moy", "atl_moy", "tsb_moy"] if c in df.columns]
    if any(df[metrics_cols].notna().any()):
        fig = px.line(
            df, x="week_start", y=metrics_cols,
            labels={"value": "Score", "week_start": "Semaine", "variable": "Métrique"},
            title="Courbe de Charge (CTL / ATL / TSB)",
        )
        fig.update_layout(legend_title_text="")
        st.plotly_chart(fig, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        if "distance_km" in df.columns:
            fig2 = px.bar(df, x="week_start", y="distance_km", title="Distance hebdo (km)")
            st.plotly_chart(fig2, use_container_width=True)
    with col2:
        if "vo2max" in df.columns and df["vo2max"].notna().any():
            fig3 = px.line(df, x="week_start", y="vo2max", title="VO2max estimé")
            st.plotly_chart(fig3, use_container_width=True)

    with st.expander("Données brutes"):
        st.dataframe(df, use_container_width=True)
