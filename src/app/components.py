"""Composants réutilisables DynaStasie — sidebar, CSS, widgets.

Toutes les couleurs sont importées depuis src.styles (source unique de vérité).
La police Satoshi est définie dans static/custom.css (servi via config.toml staticFolderPath).
"""

from __future__ import annotations

import datetime
from pathlib import Path

import streamlit as st

from src.styles import (
    CHART_COLORS,
    GRAY,
    MODE_COLORS,
    PALETTE,
    RANK_COLORS,
    SCREEN_APP_COLORS,
    TRANSPARENT,
    TREEMAP_COLORS,
    VIGUEUR_COLORS,
    WHITE,
)

# Re-export pour que les vues puissent importer depuis un seul endroit.
__all__ = [
    "PALETTE",
    "RANK_COLORS",
    "VIGUEUR_COLORS",
    "MODE_COLORS",
    "TREEMAP_COLORS",
    "CHART_COLORS",
    "SCREEN_APP_COLORS",
    "GRAY",
    "WHITE",
    "TRANSPARENT",
    "inject_theme",
    "render_sidebar",
]

# ── Widget Deezer ─────────────────────────────────────────────────────────────
_DEEZER_WIDGET = """
<iframe title="deezer-widget"
  src="https://widget.deezer.com/widget/light/show/2101202"
  width="100%" height="190" frameborder="0"
  allowtransparency="true"
  allow="encrypted-media; clipboard-write">
</iframe>
"""

# ── Injection CSS / Police ────────────────────────────────────────────────────


def inject_theme() -> None:
    """Injecte static/custom.css — police Satoshi + surcharges typographiques."""
    css_path = Path(__file__).parent / "static" / "custom.css"
    css = css_path.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


# ── Chrono Focus sidebar ──────────────────────────────────────────────────────


def _render_focus_sidebar(cw: dict | None) -> None:
    from src.core.focus_manager import (
        get_active_session,
        get_week_sessions,
        start_focus_session,
        stop_focus_session,
    )

    st.markdown("**Chrono Focus**")
    active = get_active_session()
    if active:
        st.warning(f"En cours · {active['heure_debut'][:5]}")
        if st.button("Stop", key="sb_stop_focus", use_container_width=True):
            _, msg = stop_focus_session()
            st.toast(msg)
            st.rerun()
    else:
        col_tag, col_btn = st.columns([3, 1])
        channel = col_tag.text_input(
            "Tag",
            value="code_local",
            key="sb_channel",
            label_visibility="collapsed",
            placeholder="Tag",
        )
        if col_btn.button("Go", key="sb_start_focus"):
            _, msg = start_focus_session(channel=channel)
            st.toast(msg)
            st.rerun()

    if cw:
        sessions = get_week_sessions(cw["id"])
        if sessions:
            total = sum(s["duree_min"] or 0 for s in sessions)
            st.caption(f"Semaine : {total:.0f} min · {total / 60:.1f} h")


# ── Log quotidien sidebar ─────────────────────────────────────────────────────


def _render_habit_sidebar() -> None:
    from src.core.habit_manager import upsert_habit_log
    from src.database.connection import db_session

    st.markdown("**Log du jour**")
    today_str = datetime.date.today().isoformat()

    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM habitude_logs WHERE date_log = ?", (today_str,)
        ).fetchone()
        rank_row = conn.execute(
            "SELECT rank FROM v_progression_quotidienne WHERE date_log = ?", (today_str,)
        ).fetchone()

    ex = dict(row) if row else {}
    rank = rank_row["rank"] if rank_row else None

    if rank:
        color = RANK_COLORS.get(rank, GRAY)
        st.markdown(
            f'<span style="background:{color};color:white;padding:2px 8px;'
            f'border-radius:12px;font-size:.75rem;font-weight:700;">{rank}</span>',
            unsafe_allow_html=True,
        )

    _key = f"sb_habit_{today_str}"
    if _key not in st.session_state:
        st.session_state[_key] = True
        st.session_state["sb_hf_recup"] = bool(ex.get("bonne_recup_8h9h"))
        st.session_state["sb_hf_focus"] = bool(ex.get("deep_focus_90min"))
        st.session_state["sb_hf_lecture"] = bool(ex.get("lecture_10min"))
        st.session_state["sb_hf_sport"] = bool(ex.get("sport_marche_45min"))
        st.session_state["sb_hf_jeune"] = bool(ex.get("jeune_intermittent"))

    with st.form("sb_habit_form"):
        st.checkbox("Récup", key="sb_hf_recup")
        st.checkbox("Focus", key="sb_hf_focus")
        st.checkbox("Lecture", key="sb_hf_lecture")
        st.checkbox("Sport", key="sb_hf_sport")
        st.checkbox("Jeûne", key="sb_hf_jeune")
        if st.form_submit_button("Enregistrer", use_container_width=True):
            upsert_habit_log(
                today_str,
                bonne_recup=st.session_state["sb_hf_recup"],
                deep_focus=st.session_state["sb_hf_focus"],
                lecture=st.session_state["sb_hf_lecture"],
                sport=st.session_state["sb_hf_sport"],
                jeune=st.session_state["sb_hf_jeune"],
            )
            st.session_state.pop(_key, None)
            st.toast(f"Log {today_str} enregistré.")
            st.rerun()


# ── Sidebar ───────────────────────────────────────────────────────────────────


def render_sidebar(cw: dict | None) -> None:
    """Barre latérale : nav, métriques, chrono focus, log quotidien, Deezer."""
    with st.sidebar:
        st.title("DYNASTASIE")
        st.markdown("---")

        if cw:
            st.subheader(cw["week_label"])
            mode = cw.get("mode_actif") or "UTC"
            st.metric("Mode", mode)
        else:
            st.info("Aucune semaine active.")

        st.markdown("---")
        _render_focus_sidebar(cw)

        st.markdown("---")
        _render_habit_sidebar()

        st.markdown("---")
        st.caption(f"Aujourd'hui : {datetime.date.today().isoformat()}")

        st.markdown("---")
        st.markdown("**Écoute**")
        st.markdown(_DEEZER_WIDGET, unsafe_allow_html=True)
