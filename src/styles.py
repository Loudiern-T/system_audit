"""DynaStasie — source unique de vérité pour les couleurs.

Mirror Python du .streamlit/config.toml [theme].
Toute couleur hex doit être définie ici et importée ; jamais codée en dur dans
les vues, collectors ou tout autre module.
"""
from __future__ import annotations

# ── Palette de marque (5 couleurs — mirror config.toml [theme]) ───────────────
PALETTE: dict[str, str] = {
    "sky_blue":   "#8ecae6",   # texte principal, axes graphiques
    "blue_green": "#219ebc",   # accents secondaires, séries données
    "deep_space": "#023047",   # fond principal, série primaire
    "amber":      "#ffb703",   # interactions (= primaryColor Streamlit)
    "tiger":      "#fb8500",   # alertes, emphase forte
}

GRAY        = "#666666"
WHITE       = "#ffffff"
TRANSPARENT = "rgba(0,0,0,0)"

# ── Mode UTC / Entreprise ─────────────────────────────────────────────────────
MODE_COLORS: dict[str, str] = {
    "UTC":        PALETTE["deep_space"],
    "Entreprise": PALETTE["blue_green"],
}

# ── Rangs quotidiens S / A / B / C / D ───────────────────────────────────────
RANK_COLORS: dict[str, str] = {
    "S": PALETTE["deep_space"],   # parfait — 5/5
    "A": PALETTE["blue_green"],   # excellent — 4/5
    "B": PALETTE["sky_blue"],     # bien — 3/5
    "C": PALETTE["amber"],        # passable — 2/5
    "D": PALETTE["tiger"],        # à retravailler — 0-1/5
}

# ── Graphiques Vigueur (CTL / ATL / TSB) ─────────────────────────────────────
VIGUEUR_COLORS: dict[str, str] = {
    "ctl_moy": PALETTE["blue_green"],   # charge chronique (fitness)
    "atl_moy": PALETTE["tiger"],        # charge aiguë (fatigue)
    "tsb_moy": PALETTE["sky_blue"],     # balance (fraîcheur)
}

# ── Sankey Finance — nœuds ────────────────────────────────────────────────────
SANKEY_NODE_COLORS: dict[str, str] = {
    "revenus":    PALETTE["amber"],
    "budget":     PALETTE["tiger"],
    "invest":     PALETTE["blue_green"],
    "pea":        PALETTE["deep_space"],
    "av_fe":      PALETTE["sky_blue"],
    "av_uc":      PALETTE["sky_blue"],
    "logement":   PALETTE["tiger"],
    "vie":        PALETTE["amber"],
    "abos":       PALETTE["sky_blue"],
    "transports": PALETTE["blue_green"],
}

SANKEY_LINK_ALPHA: dict[str, str] = {
    "revenus":    "rgba(255,183,3,0.30)",
    "budget":     "rgba(251,133,0,0.25)",
    "invest":     "rgba(33,158,188,0.30)",
    "logement":   "rgba(251,133,0,0.30)",
    "vie":        "rgba(255,183,3,0.25)",
    "abos":       "rgba(142,202,230,0.30)",
    "transports": "rgba(33,158,188,0.25)",
    "default":    "rgba(200,200,200,0.25)",
}

# ── Treemap Patrimoine — classe d'actifs ──────────────────────────────────────
TREEMAP_COLORS: dict[str, str] = {
    "Liquidités":  PALETTE["sky_blue"],
    "Livrets":     PALETTE["blue_green"],
    "Actions":     PALETTE["tiger"],
    "Fonds euros": PALETTE["amber"],
    "Immobilier":  PALETTE["deep_space"],
    "root":        PALETTE["deep_space"],
}

# ── Dashboard HTML standalone — thème clair (non-Streamlit) ──────────────────
HTML: dict[str, str] = {
    "bg":          "#F6F5F3",
    "card":        "#ffffff",
    "text":        "#1A1A2E",
    "text_muted":  "#9A9A9A",
    "border":      "#EDEDEB",
    "item_bg":     "#F9F8F7",
    "total_bg":    "#1A1A2E",
    "accent":      "#E07A00",
    "btn_default": "#1A1A2E",
    "btn_ok":      "#78C8B8",
    "btn_error":   "#E88C9C",
    "pct":         "#B0B0B0",
}
