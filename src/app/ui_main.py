from __future__ import annotations

import datetime
import sys
from pathlib import Path

# Assure que la racine du projet est dans sys.path quel que soit le répertoire de lancement
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from src.database.connection import db_session, init_db
from src.app.views import dashboard, finance, focus_habits, vigueur

st.set_page_config(
    page_title="DynaStasie OS",
    page_icon="🦅",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()

today = datetime.date.today().isoformat()

with db_session() as conn:
    current_week = conn.execute(
        """SELECT * FROM semaines_audit
           WHERE week_start <= ? AND date(week_start, '+6 days') >= ?""",
        (today, today),
    ).fetchone()

cw = dict(current_week) if current_week else None

# ── Barre latérale ────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🦅 DYNASTASIE OS")
    st.markdown("---")

    if cw:
        st.subheader(cw["week_label"])
        mode = cw.get("mode_actif") or "UTC"
        friction = cw.get("friction_score") or 0
        st.metric("Mode", mode)
        st.metric("Friction", f"{friction:.0f} / 8")
        st.progress(min(int(friction / 8 * 100), 100))
    else:
        st.info("Aucune semaine active.")

    st.markdown("---")
    st.caption(f"Aujourd'hui : {today}")

# ── Onglets principaux (Le Pentagone) ─────────────────────────────────────────
tab_hub, tab_focus, tab_vigueur, tab_finance = st.tabs([
    "🏛️ Hub (Pentagone)",
    "⏱️ Focus & Habitudes",
    "🏃 Vigueur",
    "📈 Finance",
])

with tab_hub:
    dashboard.render(cw)

with tab_focus:
    focus_habits.render(cw)

with tab_vigueur:
    vigueur.render()

with tab_finance:
    finance.render()
