from __future__ import annotations

import streamlit as st

from src.app.components import GRAY, PALETTE, VIGUEUR_COLORS
from src.database.connection import db_session

_VO2MAX_TARGET = 70.0


def render() -> None:
    st.header("Vigueur — Charge d'Entraînement & Forme")

    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM v_vigueur_hebdo ORDER BY week_start DESC LIMIT 26"
        ).fetchall()

    if not rows:
        st.info("Aucune donnée Intervals.icu synchronisée. Lancez `python main.py vigueur`.")
        return

    try:
        import pandas as pd
        import plotly.graph_objects as go
        import plotly.express as px
    except ImportError:
        st.error("pandas et plotly requis : `pip install pandas plotly`")
        return

    df = pd.DataFrame([dict(r) for r in rows]).sort_values("week_start")

    # ── CTL / ATL / TSB avec zones colorées ──────────────────────────────────
    metrics_cols = [c for c in ["ctl_moy", "atl_moy", "tsb_moy"] if c in df.columns]
    if metrics_cols and df[metrics_cols].notna().any().any():
        fig_tsb = go.Figure()

        # Zones TSB
        x_range = [df["week_start"].min(), df["week_start"].max()]
        fig_tsb.add_hrect(y0=-100, y1=-15,
                          fillcolor="rgba(220,50,50,0.08)", line_width=0,
                          annotation_text="Surmenage", annotation_position="left")
        fig_tsb.add_hrect(y0=-15, y1=0,
                          fillcolor="rgba(255,165,0,0.08)", line_width=0,
                          annotation_text="Fatigue", annotation_position="left")
        fig_tsb.add_hrect(y0=0, y1=100,
                          fillcolor="rgba(50,180,80,0.06)", line_width=0,
                          annotation_text="Forme", annotation_position="left")
        fig_tsb.add_hline(y=0, line_dash="dot", line_color="rgba(0,0,0,0.3)", line_width=1)

        names  = {"ctl_moy": "CTL (Forme Long)", "atl_moy": "ATL (Fatigue)", "tsb_moy": "TSB (Fraîcheur)"}
        for col in metrics_cols:
            fig_tsb.add_trace(go.Scatter(
                x=df["week_start"], y=df[col],
                mode="lines+markers",
                name=names.get(col, col),
                line=dict(color=VIGUEUR_COLORS.get(col, GRAY), width=2),
                marker=dict(size=5),
            ))

        fig_tsb.update_layout(
            title="Courbe de Charge — CTL / ATL / TSB",
            xaxis_title="Semaine", yaxis_title="Score",
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
            height=340, margin=dict(l=0, r=0, t=60, b=0),
        )
        st.plotly_chart(fig_tsb, use_container_width=True)

    # ── Distance hebdo + VO2max ───────────────────────────────────────────────
    col1, col2 = st.columns(2)
    with col1:
        if "distance_km" in df.columns and df["distance_km"].notna().any():
            fig2 = px.bar(df, x="week_start", y="distance_km",
                          title="Distance hebdo (km)",
                          color_discrete_sequence=[PALETTE["blue_green"]])
            fig2.update_layout(height=260, margin=dict(l=0, r=0, t=40, b=0))
            st.plotly_chart(fig2, use_container_width=True)

    with col2:
        if "vo2max" in df.columns and df["vo2max"].notna().any():
            fig3 = go.Figure()
            fig3.add_trace(go.Scatter(
                x=df["week_start"], y=df["vo2max"],
                mode="lines+markers",
                name="VO2max",
                line=dict(color=PALETTE["amber"], width=2),
                marker=dict(size=5),
            ))
            # Ligne cible VO2max = 70 (BLUEPRINT : objectif du Temple)
            fig3.add_hline(
                y=_VO2MAX_TARGET,
                line_dash="dash",
                line_color="rgba(100,180,100,0.7)",
                annotation_text=f"Cible {_VO2MAX_TARGET:.0f}",
                annotation_position="right",
            )
            fig3.update_layout(
                title="VO2max estimé",
                yaxis_title="VO2max (mL/kg/min)",
                height=260, margin=dict(l=0, r=0, t=40, b=0),
            )
            st.plotly_chart(fig3, use_container_width=True)

    with st.expander("Données brutes"):
        st.dataframe(df, use_container_width=True, hide_index=True)
