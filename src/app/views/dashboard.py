from __future__ import annotations

import json

import streamlit as st

from src.app.components import MODE_COLORS, PALETTE
from src.database.connection import db_session


# ── Normalisation Pentagone ───────────────────────────────────────────────────

_TARGETS = {
    "FORGE":      1200.0,  # min focus/semaine (4h × 5j)
    "LOGOS":      7.0,     # sessions lecture (1/jour)
    "VIGUEUR":    5.0,     # sessions sport
    "RÉSONNANCE": 7.0,     # nuits bonne récup
}


def _pentagon_scores(cw: dict) -> dict[str, float]:
    """Retourne les scores 0-100 pour chaque axe du Pentagone."""
    focus  = min((cw.get("deep_focus_min") or 0) / _TARGETS["FORGE"]  * 100, 100)
    logos  = min((cw.get("sessions_lecture") or 0) / _TARGETS["LOGOS"]  * 100, 100)
    vigeur = min((cw.get("sessions_sport") or 0) / _TARGETS["VIGUEUR"] * 100, 100)
    reson  = min((cw.get("nuits_bonne_recup") or 0) / _TARGETS["RÉSONNANCE"] * 100, 100)
    # SYSTÈME : friction 0 → 100 %, friction 8 → 0 %
    friction = cw.get("friction_score") or 0
    systeme = max(0.0, 100.0 - friction * 12.5)
    return {
        "FORGE":      round(focus, 1),
        "LOGOS":      round(logos, 1),
        "VIGUEUR":    round(vigeur, 1),
        "RÉSONNANCE": round(reson, 1),
        "SYSTÈME":    round(systeme, 1),
    }


def _energy_bar(scores: dict[str, float]) -> float:
    return round(sum(scores.values()) / len(scores), 1)


# ── Red Flags (BLUEPRINT II.3) ────────────────────────────────────────────────

def _detect_red_flags() -> list[tuple[str, str]]:
    """
    Retourne une liste de (level, message) pour les alertes BLUEPRINT.
    level : 'error' | 'warning'
    """
    flags: list[tuple[str, str]] = []
    with db_session() as conn:
        # Règle 1 : ≥ 2 semaines consécutives sans log habitudes
        weeks_no_habits = conn.execute("""
            SELECT sa.week_start
            FROM semaines_audit sa
            LEFT JOIN habitude_logs hl ON hl.semaine_id = sa.id
            WHERE hl.id IS NULL
            ORDER BY sa.week_start DESC
            LIMIT 2
        """).fetchall()
        if len(weeks_no_habits) >= 2:
            flags.append(("error", "2 semaines consécutives sans log d'habitudes — perte de cap imminente."))

        # Règle 2 : dernière semaine complète avec sessions_sport = 0
        last_sport = conn.execute("""
            SELECT sessions_sport FROM semaines_audit
            WHERE sessions_sport IS NOT NULL
            ORDER BY week_start DESC LIMIT 1
        """).fetchone()
        if last_sport and last_sport["sessions_sport"] == 0:
            flags.append(("warning", "Aucune session de sport la semaine passée — décadence de la vigueur."))

        # Règle 3 : friction ≥ 6 deux semaines de suite
        high_friction = conn.execute("""
            SELECT week_start, friction_score FROM semaines_audit
            WHERE friction_score IS NOT NULL
            ORDER BY week_start DESC LIMIT 2
        """).fetchall()
        if len(high_friction) >= 2 and all(r["friction_score"] >= 6 for r in high_friction):
            flags.append(("error", f"Friction ≥ 6 deux semaines de suite ({high_friction[0]['week_start']}, {high_friction[1]['week_start']}) — revoir les priorités."))

    return flags


# ── Historique 13 semaines ────────────────────────────────────────────────────

def _render_history() -> None:
    with db_session() as conn:
        rows = conn.execute("""
            SELECT sa.week_start, sa.week_label, sa.mode_actif, sa.friction_score,
                   sa.deep_focus_min, sa.sessions_sport, sa.nuits_bonne_recup,
                   ROUND(AVG(vp.pct), 0) AS adherence_pct
            FROM semaines_audit sa
            LEFT JOIN v_progression_quotidienne vp ON vp.semaine_id = sa.id
            GROUP BY sa.id
            ORDER BY sa.week_start DESC
            LIMIT 13
        """).fetchall()

    if not rows:
        return

    try:
        import pandas as pd
        df = pd.DataFrame([dict(r) for r in rows])
        df = df.rename(columns={
            "week_label":      "Semaine",
            "mode_actif":      "Mode",
            "friction_score":  "Friction",
            "deep_focus_min":  "Focus (min)",
            "sessions_sport":  "Sport",
            "nuits_bonne_recup": "Récup",
            "adherence_pct":   "Adhésion %",
        })
        df = df.drop(columns=["week_start"])
        st.dataframe(df, use_container_width=True, hide_index=True)
    except Exception:
        for r in rows:
            st.text(f"{r['week_label']} | {r['mode_actif']} | F:{r['friction_score']} | {r['deep_focus_min']}min focus")


# ── Rendu principal ───────────────────────────────────────────────────────────

def render(current_week: dict | None) -> None:
    st.header("Le Pentagone — Vue d'Ensemble")

    if not current_week:
        st.warning("Aucune semaine d'audit active. Enregistrez un log pour initialiser.")
        return

    # Badge mode
    mode = current_week.get("mode_actif") or "UTC"
    mode_color = MODE_COLORS.get(mode, PALETTE["deep_space"])
    st.markdown(
        f'<span style="background:{mode_color};color:white;padding:4px 14px;'
        f'border-radius:20px;font-size:.85rem;font-weight:600;">⚙ Mode {mode}</span>',
        unsafe_allow_html=True,
    )
    st.markdown(f"**{current_week['week_label']}**")
    st.markdown("---")

    scores = _pentagon_scores(current_week)
    energy = _energy_bar(scores)

    col_radar, col_right = st.columns([1.4, 1], gap="large")

    # Radar Pentagone
    with col_radar:
        try:
            import plotly.graph_objects as go

            axes = list(scores.keys()) + [list(scores.keys())[0]]
            vals = list(scores.values()) + [list(scores.values())[0]]

            fig = go.Figure()
            # Zone cible (100 %)
            fig.add_trace(go.Scatterpolar(
                r=[100] * len(axes), theta=axes,
                fill="toself",
                fillcolor="rgba(100,180,255,0.06)",
                line=dict(color="rgba(100,180,255,0.3)", width=1, dash="dot"),
                name="Cible",
                hoverinfo="skip",
            ))
            # Score réel
            fig.add_trace(go.Scatterpolar(
                r=vals, theta=axes,
                fill="toself",
                fillcolor="rgba(26,26,46,0.18)",
                line=dict(color=PALETTE["deep_space"], width=2.5),
                name="Semaine actuelle",
                hovertemplate="%{theta} : %{r:.0f}%<extra></extra>",
            ))
            fig.update_layout(
                polar=dict(
                    radialaxis=dict(visible=True, range=[0, 100], tickfont=dict(size=9), showticklabels=False),
                    angularaxis=dict(tickfont=dict(size=12, color=PALETTE["sky_blue"])),
                    bgcolor="rgba(0,0,0,0)",
                ),
                showlegend=False,
                margin=dict(l=40, r=40, t=40, b=20),
                height=320,
                paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig, use_container_width=True)
        except ImportError:
            st.info("Plotly requis pour le radar.")

    # Métriques droite
    with col_right:
        st.markdown("**Énergie Système**")
        energy_color = "normal" if energy >= 60 else ("off" if energy < 30 else "inverse")
        st.metric("Score global", f"{energy:.0f} / 100", delta=None)
        st.progress(int(energy))

        st.markdown("---")
        for pilier, score in scores.items():
            icon = {"FORGE": "🔨", "LOGOS": "📚", "VIGUEUR": "🏃", "RÉSONNANCE": "🛌", "SYSTÈME": "⚙"}.get(pilier, "")
            st.markdown(f"{icon} **{pilier}** — {score:.0f}%")

    # Habitudes hebdo
    st.markdown("---")
    with db_session() as conn:
        hab = conn.execute(
            "SELECT * FROM v_habitudes_hebdo WHERE id = ?", (current_week["id"],)
        ).fetchone()

    col_h1, col_h2, col_h3, col_h4, col_h5 = st.columns(5)
    col_h1.metric("Deep Focus", f"{current_week.get('deep_focus_min') or 0:.0f} min")
    col_h2.metric("Récup", f"{current_week.get('nuits_bonne_recup') or 0} / 7")
    col_h3.metric("Sport", f"{current_week.get('sessions_sport') or 0} séances")
    col_h4.metric("VO2max", f"{current_week.get('vo2max') or '—'}")
    col_h5.metric("Capital", f"{current_week.get('capital_eur') or 0:,.0f} €")

    if hab and hab["jours_loggues"]:
        pct = hab["taux_global_pct"] or 0
        st.markdown(f"**Adhésion hebdo :** {pct:.0f}%")
        st.progress(int(pct))

    # Red Flags
    st.markdown("### Alertes Système")
    flags = _detect_red_flags()
    if flags:
        for level, msg in flags:
            if level == "error":
                st.error(msg)
            else:
                st.warning(msg)
    else:
        friction = current_week.get("friction_score") or 0
        if friction >= 6:
            st.error(f"Score de friction élevé ({friction:.0f}/8) — revoir les priorités.")
        elif friction >= 3:
            st.warning(f"Score de friction modéré ({friction:.0f}/8) — surveiller.")
        else:
            st.success("Intégrité système OK. Aucun signal de dérive détecté.")

    # Historique 13 semaines
    with st.expander("Historique des 13 dernières semaines"):
        _render_history()
