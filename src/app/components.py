"""Composants réutilisables DynaStasie — sidebar, CSS, widgets."""
from __future__ import annotations

import datetime

import streamlit as st

# ── Palette (miroir de .streamlit/config.toml) ────────────────────────────────
# Source unique de vérité pour les couleurs utilisées dans les figures Plotly
# et les éléments HTML custom. NE PAS définir de couleurs ailleurs.
PALETTE = {
    "sky_blue":   "#8ecae6",  # texte / axes
    "blue_green": "#219ebc",  # accents secondaires
    "deep_space": "#023047",  # fond / séries principales
    "amber":      "#ffb703",  # highlight / boutons (= primaryColor config.toml)
    "tiger":      "#fb8500",  # alertes / emphase forte
}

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
    """Injecte Futura® et les surcharges CSS de la charte graphique.

    Futura® est une police commerciale. Elle est utilisée via local() (disponible
    si installée sur la machine hôte). En production distante, Century Gothic
    ou Trebuchet MS constituent le fallback le plus fidèle.
    font-weight: 100 correspond à la variante Futura® Thin / Extra Light.
    """
    st.markdown(
        """
<style>
/* ── Futura® 100 (Thin) — fallback Century Gothic ── */
@font-face {
  font-family: 'Futura';
  src: local('Futura ExtraLight'), local('Futura-ExtraLight'),
       local('Futura Light'),      local('Futura-Light'),
       local('Century Gothic'),    local('CenturyGothic');
  font-weight: 100;
  font-style: normal;
}

html, body, [class*="css"] {
  font-family: 'Futura', 'Century Gothic', 'Trebuchet MS', sans-serif !important;
  font-weight: 100;
  letter-spacing: 0.04em;
}

h1, h2, h3 {
  letter-spacing: 0.10em;
  font-weight: 200;
  text-transform: uppercase;
}

/* Ajuste la police dans les onglets Streamlit */
button[data-baseweb="tab"] {
  font-family: 'Futura', 'Century Gothic', sans-serif !important;
  letter-spacing: 0.08em;
}
</style>
        """,
        unsafe_allow_html=True,
    )


# ── Sidebar ───────────────────────────────────────────────────────────────────

def render_sidebar(cw: dict | None) -> None:
    """Rend la barre latérale : navigation, métriques semaine, widget Deezer."""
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

        # ── Podcast Deezer ────────────────────────────────────────────────────
        st.markdown("---")
        st.markdown("**Écoute**")
        st.markdown(_DEEZER_WIDGET, unsafe_allow_html=True)
