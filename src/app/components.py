"""Composants réutilisables DynaStasie — sidebar, CSS, widgets.

Toutes les couleurs sont importées depuis src.styles (source unique de vérité).
"""
from __future__ import annotations

import datetime

import streamlit as st

from src.styles import (
    GRAY,
    MODE_COLORS,
    PALETTE,
    RANK_COLORS,
    TRANSPARENT,
    TREEMAP_COLORS,
    VIGUEUR_COLORS,
    WHITE,
)

# Re-export pour que les vues puissent importer depuis un seul endroit.
__all__ = [
    "PALETTE", "RANK_COLORS", "VIGUEUR_COLORS", "MODE_COLORS",
    "TREEMAP_COLORS", "GRAY", "WHITE", "TRANSPARENT",
    "inject_theme", "render_sidebar",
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
    """Injecte Satoshi Variable depuis static/fonts + surcharges CSS de charte.

    La police est servie via staticFolderPath (config.toml [server]) au chemin
    /app/static/fonts/Satoshi-Variable.woff2. Aucun réseau externe requis.
    font-weight 300 = Satoshi Light (variante par défaut).
    """
    st.markdown(
        """
<style>
@font-face {
  font-family: 'Satoshi';
  src: url('/app/static/fonts/Satoshi-Variable.woff2') format('woff2'),
       url('/app/static/fonts/Satoshi-Variable.woff')  format('woff'),
       url('/app/static/fonts/Satoshi-Variable.ttf')   format('truetype');
  font-weight: 300 900;
  font-display: swap;
  font-style: normal;
}

html, body, [class*="css"] {
  font-family: 'Satoshi', sans-serif !important;
  font-weight: 300;
  letter-spacing: 0.03em;
}

h1, h2, h3 {
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

button[data-baseweb="tab"] {
  font-family: 'Satoshi', sans-serif !important;
  letter-spacing: 0.05em;
}
</style>
        """,
        unsafe_allow_html=True,
    )


# ── Sidebar ───────────────────────────────────────────────────────────────────

def render_sidebar(cw: dict | None) -> None:
    """Rend la barre latérale : nav, métriques semaine, widget Deezer."""
    with st.sidebar:
        st.title("DYNASTASIE")
        st.markdown("---")

        if cw:
            st.subheader(cw["week_label"])
            mode     = cw.get("mode_actif") or "UTC"
            friction = cw.get("friction_score") or 0
            st.metric("Mode", mode)
            st.metric("Friction", f"{friction:.0f} / 8")
            st.progress(min(int(friction / 8 * 100), 100))
        else:
            st.info("Aucune semaine active.")

        st.markdown("---")
        st.caption(f"Aujourd'hui : {datetime.date.today().isoformat()}")

        st.markdown("---")
        st.markdown("**Écoute**")
        st.markdown(_DEEZER_WIDGET, unsafe_allow_html=True)
