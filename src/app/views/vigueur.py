from __future__ import annotations

import datetime

import streamlit as st

from src.app.components import (
    CHART_COLORS,
    GRAY,
    PALETTE,
    SCREEN_APP_COLORS,
    TRANSPARENT,
    VIGUEUR_COLORS,
)
from src.database.connection import db_session

# ─────────────────────────────────────────────────────────────────────────────
# DONNÉES STATIQUES
# ─────────────────────────────────────────────────────────────────────────────

_VO2MAX_ACTUEL = 58.5

_MACRO_CYCLE = [
    {
        "Phase": "Transition Force → Puissance",
        "Début": "2026-01-19",
        "Fin": "2026-03-01",
        "Focus": "Stato-Dynamique",
    },
    {
        "Phase": "Rééducation Ischio droit",
        "Début": "2026-03-16",
        "Fin": "2026-04-26",
        "Focus": "Kiné / Haut du corps",
    },
    {
        "Phase": "Optimisation VO2max",
        "Début": "2026-04-27",
        "Fin": "2026-06-21",
        "Focus": "Rameur / Pousser le plafond",
    },
    {
        "Phase": "Affûtage GR20",
        "Début": "2026-06-22",
        "Fin": "2026-06-30",
        "Focus": "Tapering / Maintien",
    },
    {
        "Phase": "Bloc GR20",
        "Début": "2026-07-01",
        "Fin": "2026-07-07",
        "Focus": "Traversée < 6j · sac 10 kg",
    },
    {
        "Phase": "Bloc FMIR",
        "Début": "2026-07-15",
        "Fin": "2026-08-03",
        "Focus": "Rusticité · stress · sommeil",
    },
    {
        "Phase": "Cycle Allure Spécifique 10km",
        "Début": "2026-08-03",
        "Fin": "2026-09-20",
        "Focus": "SV2 — Seuil Anaérobie",
    },
    {
        "Phase": "Affûtage final",
        "Début": "2026-09-21",
        "Fin": "2026-10-04",
        "Focus": "Pic de forme",
    },
    {
        "Phase": "TOUT RENNES COURT 10km",
        "Début": "2026-10-06",
        "Fin": "2026-10-06",
        "Focus": "Objectif Sub 35' · 17,1 km/h",
    },
]


# ─────────────────────────────────────────────────────────────────────────────
# DATA
# ─────────────────────────────────────────────────────────────────────────────


def _load_data() -> tuple:
    try:
        import pandas as pd
    except ImportError:
        return None, None, None

    try:
        with db_session() as conn:
            rows_w = conn.execute(
                "SELECT * FROM v_vigueur_hebdo ORDER BY week_start DESC LIMIT 26"
            ).fetchall()
            rows_d = conn.execute(
                """SELECT date_entry, hrv, rhr, sleep_min, steps, ctl, atl, tsb
                   FROM vigueur_entries ORDER BY date_entry DESC LIMIT 7"""
            ).fetchall()
            rows_daily = conn.execute(
                """SELECT date_entry, ctl, atl, tsb, tss
                   FROM vigueur_entries WHERE ctl IS NOT NULL
                   ORDER BY date_entry ASC"""
            ).fetchall()
    except Exception:
        import pandas as pd

        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    import pandas as pd

    df_w = (
        pd.DataFrame([dict(r) for r in rows_w]).sort_values("week_start")
        if rows_w
        else pd.DataFrame()
    )
    df_d = (
        pd.DataFrame([dict(r) for r in rows_d]).sort_values("date_entry")
        if rows_d
        else pd.DataFrame()
    )
    df_daily = pd.DataFrame([dict(r) for r in rows_daily]) if rows_daily else pd.DataFrame()
    return df_w, df_d, df_daily


def _latest(df, col: str):
    if df is None or df.empty or col not in df.columns:
        return None
    vals = df[col].dropna()
    return float(vals.iloc[-1]) if not vals.empty else None


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────


def _phase_status(start: str, end: str) -> str:
    today = datetime.date.today()
    if today < datetime.date.fromisoformat(start):
        return "À VENIR"
    if today > datetime.date.fromisoformat(end):
        return "PASSÉ"
    return "EN COURS"


def _fmt(v, decimals: int = 1, suffix: str = "") -> str:
    if v is None:
        return "—"
    return f"{int(round(v))}{suffix}" if decimals == 0 else f"{v:.{decimals}f}{suffix}"


def _form_status(tsb) -> tuple[str, str]:
    if tsb is None:
        return "—", GRAY
    if tsb < -30:
        return "SURMENAGE", PALETTE["tiger"]
    if tsb < -10:
        return "OPTIMAL", VIGUEUR_COLORS["optimal"]
    if tsb < 5:
        return "ZONE GRISE", GRAY
    if tsb < 20:
        return "FRESH", VIGUEUR_COLORS["fresh"]
    return "TRANSITION", PALETTE["sky_blue"]


def _kpi_html(label: str, value: str, sub: str = "", color: str | None = None) -> str:
    c = color or PALETTE["sky_blue"]
    sub_line = (
        f'<div style="font-size:.58rem;color:{PALETTE["blue_green"]};margin-top:2px">{sub}</div>'
        if sub
        else ""
    )
    return (
        f'<div style="text-align:center;padding:8px 2px 4px;flex:1;min-width:0">'
        f'<div style="font-size:1.8rem;font-weight:200;color:{c};line-height:1">{value}</div>'
        f'<div style="font-size:.6rem;font-weight:300;color:{PALETTE["sky_blue"]};'
        f'letter-spacing:.12em;text-transform:uppercase;margin-top:3px">{label}</div>'
        f"{sub_line}"
        f"</div>"
    )


def _base_layout(height: int = 160) -> dict:
    return dict(
        paper_bgcolor=TRANSPARENT,
        plot_bgcolor=TRANSPARENT,
        font_family="Satoshi",
        font_color=PALETTE["sky_blue"],
        font_size=9,
        showlegend=False,
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            showline=True,
            linecolor=PALETTE["blue_green"],
            linewidth=1,
            tickfont=dict(size=8),
        ),
        yaxis=dict(showgrid=False, zeroline=False, showline=False, tickfont=dict(size=8)),
        height=height,
        margin=dict(l=4, r=4, t=8, b=24),
    )


def _empty_chart(height: int = 110) -> None:
    st.markdown(
        f'<div style="height:{height}px;display:flex;align-items:center;'
        f"justify-content:center;font-size:.6rem;color:{GRAY};"
        f'letter-spacing:.08em">SYNC REQUIS</div>',
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
# SECTIONS
# ─────────────────────────────────────────────────────────────────────────────


def _render_hero(df_w, df_d) -> None:
    today = datetime.date.today()
    phase = next(
        (p for p in _MACRO_CYCLE if _phase_status(p["Début"], p["Fin"]) == "EN COURS"),
        None,
    )
    tsb = _latest(df_d, "tsb")
    form_label, form_color = _form_status(tsb)

    if phase:
        days_left = (datetime.date.fromisoformat(phase["Fin"]) - today).days
        phase_txt = f"{phase['Phase'].upper()}  ·  {phase['Focus']}  ·  {days_left}J"
    else:
        phase_txt = "AUCUNE PHASE ACTIVE"

    st.markdown(
        f'<div style="display:flex;justify-content:space-between;align-items:center;'
        f'padding:2px 0 6px">'
        f'<span style="font-size:.68rem;font-weight:300;color:{PALETTE["blue_green"]};'
        f'letter-spacing:.14em">{phase_txt}</span>'
        f'<span style="font-size:.6rem;font-weight:600;color:{form_color};'
        f'letter-spacing:.1em;border:1px solid {form_color};padding:2px 10px">'
        f"{form_label}</span>"
        f"</div>"
        f'<div style="font-size:.58rem;color:{PALETTE["sky_blue"]};opacity:.5;'
        f'letter-spacing:.1em;margin-bottom:6px">'
        f"SUB 35'  ·  17,1 KM/H  ·  TOUT RENNES COURT  ·  06/10/2026"
        f"</div>",
        unsafe_allow_html=True,
    )


def _render_kpi_strip(df_w, df_d) -> None:
    # CTL/ATL/TSB from most recent daily entry (not weekly average)
    ctl = _latest(df_d, "ctl")
    atl = _latest(df_d, "atl")
    tsb = _latest(df_d, "tsb")
    vo2 = _latest(df_w, "vo2max") or _VO2MAX_ACTUEL
    tss = _latest(df_w, "tss_total")

    tsb_color = (
        PALETTE["tiger"]
        if (tsb or 0) < -30
        else VIGUEUR_COLORS["optimal"]
        if (tsb or 0) < -10
        else GRAY
        if (tsb or 0) < 5
        else VIGUEUR_COLORS["fresh"]
        if (tsb or 0) < 20
        else PALETTE["sky_blue"]
    )

    items = [
        ("CTL", _fmt(ctl, 0), "Fitness", PALETTE["blue_green"]),
        ("ATL", _fmt(atl, 0), "Fatigue", PALETTE["tiger"]),
        ("Forme", _fmt(tsb, 1), "TSB", tsb_color),
        ("VO2max", _fmt(vo2, 1), "mL/kg/min", PALETTE["amber"]),
        ("TSS", _fmt(tss, 0), "/semaine", PALETTE["sky_blue"]),
    ]
    strip = (
        '<div style="display:flex;justify-content:space-evenly;'
        'align-items:flex-start;flex-wrap:nowrap;gap:0">'
        + "".join(_kpi_html(lbl, v, s, c) for lbl, v, s, c in items)
        + "</div>"
    )
    st.markdown(strip, unsafe_allow_html=True)

    st.markdown(
        f'<hr style="margin:2px 0 8px;border:none;border-top:1px solid {PALETTE["blue_green"]};opacity:.2">',
        unsafe_allow_html=True,
    )


_RANGE_DAYS = {"1S": 7, "1M": 30, "3M": 91, "6M": 182, "1A": 365, "TOUT": 9999}

_TSB_ZONES = [
    # (y0, y1, fill_color, label, label_color)
    (20, 200, CHART_COLORS["tsb_transition_fill"], "TRANSITION", GRAY),
    (5, 20, CHART_COLORS["tsb_fresh_fill"], "FRESH", VIGUEUR_COLORS["fresh"]),
    (-10, 5, CHART_COLORS["tsb_grey_fill"], "GREY ZONE", GRAY),
    (-30, -10, CHART_COLORS["tsb_optimal_fill"], "OPTIMAL", VIGUEUR_COLORS["optimal"]),
    (-200, -30, CHART_COLORS["tsb_highrisk_fill"], "HIGH RISK", PALETTE["tiger"]),
]


def _render_charge_chart(df_daily) -> None:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    if df_daily is None or df_daily.empty:
        st.caption("Aucune donnée — lancez `python main.py vigueur`.")
        return

    # ── Time range selector (query params pour partage URL) ───────
    keys = list(_RANGE_DAYS.keys())
    try:
        qp_range = st.query_params.get("vigueur_range", "3M")
        default_idx = keys.index(qp_range) if qp_range in keys else 2
    except Exception:
        default_idx = 2

    sel = st.radio(
        "range",
        keys,
        index=default_idx,
        horizontal=True,
        label_visibility="collapsed",
        key="vigueur_range_radio",
    )
    st.query_params["vigueur_range"] = sel

    cutoff = (datetime.date.today() - datetime.timedelta(days=_RANGE_DAYS[sel])).isoformat()
    df = df_daily[df_daily["date_entry"] >= cutoff].copy()
    if df.empty:
        df = df_daily.copy()

    # Indicateur de données disponibles
    n_days = len(df)
    data_from = df["date_entry"].min() if not df.empty else "—"
    st.markdown(
        f'<div style="font-size:.58rem;color:{GRAY};letter-spacing:.08em;'
        f'margin:-4px 0 4px">{n_days} jours · {data_from}</div>',
        unsafe_allow_html=True,
    )

    has_tss = "tss" in df.columns and df["tss"].notna().any()

    # ── Dual-panel figure (secondary_y pour les barres TSS) ───────
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.58, 0.42],
        vertical_spacing=0.02,
        specs=[[{"secondary_y": True}], [{"secondary_y": False}]],
    )

    # Barres TSS sur axe secondaire (droite, hidden labels)
    if has_tss:
        fig.add_trace(
            go.Bar(
                x=df["date_entry"],
                y=df["tss"],
                name="Charge (TSS)",
                marker_color=VIGUEUR_COLORS["tss_bar"],
                marker_line_width=0,
            ),
            row=1,
            col=1,
            secondary_y=True,
        )

    # CTL + ATL sur axe primaire (gauche)
    fig.add_trace(
        go.Scatter(
            x=df["date_entry"],
            y=df["ctl"],
            mode="lines",
            name="Fitness (CTL)",
            line=dict(color=VIGUEUR_COLORS["ctl_moy"], width=2),
        ),
        row=1,
        col=1,
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=df["date_entry"],
            y=df["atl"],
            mode="lines",
            name="Fatigue (ATL)",
            line=dict(color=VIGUEUR_COLORS["atl_moy"], width=2),
        ),
        row=1,
        col=1,
        secondary_y=False,
    )

    # Panel 2 — TSB / Form + zones
    for y0, y1, fill, label, lcolor in _TSB_ZONES:
        fig.add_hrect(
            y0=y0,
            y1=y1,
            fillcolor=fill,
            line_width=0,
            annotation_text=label,
            annotation_position="left",
            annotation_font=dict(size=8, color=lcolor),
            row=2,
            col=1,
        )
    fig.add_hline(
        y=0, line_dash="dot", line_color=CHART_COLORS["tsb_zero_line"], line_width=1, row=2, col=1
    )

    # Courbe TSB
    fig.add_trace(
        go.Scatter(
            x=df["date_entry"],
            y=df["tsb"],
            mode="lines",
            name="Form (TSB)",
            line=dict(color=VIGUEUR_COLORS["tsb_moy"], width=1.6),
            fill="tozeroy",
            fillcolor=VIGUEUR_COLORS["tsb_fill"],
        ),
        row=2,
        col=1,
    )

    # Dot sur la valeur la plus récente
    last = df.iloc[-1]
    tsb_last = last.get("tsb") if hasattr(last, "get") else last["tsb"]
    if tsb_last is not None:
        fig.add_trace(
            go.Scatter(
                x=[last["date_entry"]],
                y=[tsb_last],
                mode="markers",
                marker=dict(size=8, color=PALETTE["amber"]),
                showlegend=False,
                hovertemplate=f"Form: {tsb_last:.1f}<extra></extra>",
            ),
            row=2,
            col=1,
        )

    # ── Layout ────────────────────────────────────────────────────
    axis_style = dict(
        showgrid=False,
        zeroline=False,
        showline=False,
        tickfont=dict(size=8, color=PALETTE["sky_blue"]),
    )
    xaxis_style = dict(
        showgrid=False,
        zeroline=False,
        showline=True,
        linecolor=PALETTE["blue_green"],
        linewidth=1,
        tickfont=dict(size=8, color=PALETTE["sky_blue"]),
    )

    fig.update_layout(
        paper_bgcolor=TRANSPARENT,
        plot_bgcolor=TRANSPARENT,
        font_family="Satoshi",
        font_color=PALETTE["sky_blue"],
        font_size=9,
        height=290,
        margin=dict(l=36, r=10, t=28, b=10),
        showlegend=True,
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(size=9), bgcolor=TRANSPARENT
        ),
        bargap=0.1,
    )
    # Axes CTL/ATL (primary left)
    fig.update_yaxes(secondary_y=False, row=1, col=1, **axis_style)
    # Axes TSS bars (secondary right — no labels)
    fig.update_yaxes(
        secondary_y=True,
        row=1,
        col=1,
        showgrid=False,
        zeroline=False,
        showline=False,
        showticklabels=False,
    )
    # Axes TSB (bottom panel)
    fig.update_yaxes(row=2, col=1, range=[-50, 30], **axis_style)
    # X axes
    fig.update_xaxes(
        row=1, col=1, showgrid=False, zeroline=False, showticklabels=False, showline=False
    )
    fig.update_xaxes(row=2, col=1, **xaxis_style)

    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def _mini_bars(df, col: str, color: str, height: int = 110) -> None:
    import plotly.graph_objects as go

    if df is None or df.empty or col not in df.columns or df[col].isna().all():
        _empty_chart(height)
        return

    labels = (
        [d[-5:] for d in df["date_entry"]] if "date_entry" in df.columns else list(range(len(df)))
    )
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=df[col],
            marker_color=color,
            marker_line_width=0,
        )
    )
    fig.update_layout(**_base_layout(height))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def _render_screen_bars(height: int = 110) -> None:
    """Stacked horizontal bar — top 5 apps, 7 derniers jours. Sans légende."""
    import plotly.graph_objects as go

    try:
        with db_session() as conn:
            rows = conn.execute("""
                SELECT app_name, ROUND(SUM(duration_seconds) / 60.0, 1) AS minutes
                FROM screen_sessions
                WHERE session_start >= datetime('now', '-7 days')
                GROUP BY app_name
                ORDER BY minutes DESC
                LIMIT 5
            """).fetchall()
    except Exception:
        _empty_chart(height)
        return

    if not rows:
        _empty_chart(height)
        return

    fig = go.Figure()
    for i, row in enumerate(rows):
        name, mins = row[0], row[1]
        fig.add_trace(
            go.Bar(
                name=name,
                x=[mins],
                y=[""],
                orientation="h",
                marker_color=SCREEN_APP_COLORS[i % len(SCREEN_APP_COLORS)],
                marker_line_width=0,
                hovertemplate=f"{name}: %{{x:.0f}} min<extra></extra>",
            )
        )

    layout = _base_layout(height)
    layout.update(
        barmode="stack",
        xaxis=dict(showgrid=False, zeroline=False, showline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showline=False, showticklabels=False),
        margin=dict(l=4, r=4, t=8, b=8),
    )
    fig.update_layout(**layout)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def _render_recovery_row(df_w, df_d) -> None:
    import plotly.graph_objects as go

    c_hrv, c_slp, c_dist, c_steps, c_screen = st.columns(5, gap="small")

    # HRV
    with c_hrv:
        hrv = _latest(df_d, "hrv")
        st.markdown(
            _kpi_html("HRV 7j", _fmt(hrv, 0, " ms"), "", PALETTE["blue_green"]),
            unsafe_allow_html=True,
        )
        _mini_bars(df_d, "hrv", PALETTE["blue_green"])

    # Sommeil
    with c_slp:
        slp = _latest(df_d, "sleep_min")
        slp_str = f"{slp / 60:.1f}h" if slp else "—"
        st.markdown(
            _kpi_html("Sommeil 7j", slp_str, "", PALETTE["sky_blue"]),
            unsafe_allow_html=True,
        )
        _mini_bars(df_d, "sleep_min", PALETTE["sky_blue"])

    # Distance hebdo
    with c_dist:
        km = _latest(df_w, "distance_km")
        st.markdown(
            _kpi_html("Distance 7j", _fmt(km, 1, " km"), "", PALETTE["blue_green"]),
            unsafe_allow_html=True,
        )
        if (
            df_w is not None
            and not df_w.empty
            and "distance_km" in df_w.columns
            and df_w["distance_km"].notna().any()
        ):
            last7 = df_w.tail(7)
            fig = go.Figure(
                go.Bar(
                    x=[d[-5:] for d in last7["week_start"]],
                    y=last7["distance_km"],
                    marker_color=PALETTE["blue_green"],
                    marker_line_width=0,
                )
            )
            fig.update_layout(**_base_layout(110))
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        else:
            _empty_chart(110)

    # Steps 7j
    with c_steps:
        steps = _latest(df_d, "steps")
        steps_str = f"{int(steps):,}".replace(",", " ") if steps else "—"
        st.markdown(
            _kpi_html("Steps 7j", steps_str, "pas · aujourd'hui", PALETTE["amber"]),
            unsafe_allow_html=True,
        )
        _mini_bars(df_d, "steps", PALETTE["amber"])

    # Temps d'écran 7j — stacked bar par app
    with c_screen:
        try:
            with db_session() as conn:
                total_row = conn.execute("""
                    SELECT ROUND(SUM(duration_seconds) / 3600.0, 1)
                    FROM screen_sessions
                    WHERE session_start >= datetime('now', '-7 days')
                """).fetchone()
            total_h = total_row[0] if total_row and total_row[0] else None
        except Exception:
            total_h = None
        total_str = f"{total_h}h" if total_h else "—"
        st.markdown(
            _kpi_html("Écran 7j", total_str, "top apps", PALETTE["tiger"]),
            unsafe_allow_html=True,
        )
        _render_screen_bars()


def _render_macro_cycle() -> None:
    today = datetime.date.today()
    rows = []
    for p in _MACRO_CYCLE:
        status = _phase_status(p["Début"], p["Fin"])
        if status == "EN COURS":
            days = (datetime.date.fromisoformat(p["Fin"]) - today).days
            days_txt = f"{days}j"
            vs = f"color:{PALETTE['amber']};font-weight:500"
            dot = f'<span style="color:{PALETTE["amber"]}">&#9679;</span>'
        elif status == "PASSÉ":
            days_txt = ""
            vs = f"color:{GRAY};opacity:.45"
            dot = f'<span style="color:{GRAY}">&#9675;</span>'
        else:
            days_txt = ""
            vs = f"color:{PALETTE['sky_blue']};opacity:.65"
            dot = f'<span style="color:{PALETTE["blue_green"]}">&#9676;</span>'

        rows.append(
            f'<tr style="border-bottom:1px solid {CHART_COLORS["table_border"]}">'
            f'<td style="{vs};padding:3px 10px;font-size:.7rem;white-space:nowrap">'
            f"{dot}&nbsp;{p['Phase']}</td>"
            f'<td style="{vs};padding:3px 8px;font-size:.68rem">{p["Focus"]}</td>'
            f'<td style="padding:3px 8px;font-size:.65rem;color:{GRAY};text-align:right;'
            f'white-space:nowrap">{p["Début"][:7]}&nbsp;{days_txt}</td>'
            f"</tr>"
        )

    st.markdown(
        '<table style="width:100%;border-collapse:collapse">' + "".join(rows) + "</table>",
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
# RENDU PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────


def render() -> None:
    st.header("VIGUEUR")

    df_w, df_d, df_daily = _load_data()

    _render_hero(df_w, df_d)
    _render_kpi_strip(df_w, df_d)
    _render_charge_chart(df_daily)

    st.markdown('<div style="height:4px"></div>', unsafe_allow_html=True)

    _render_recovery_row(df_w, df_d)

    st.markdown(
        f'<hr style="margin:10px 0 6px;border:none;border-top:1px solid {CHART_COLORS["section_border"]}">',
        unsafe_allow_html=True,
    )

    st.markdown(
        f'<div style="font-size:.6rem;font-weight:300;color:{PALETTE["blue_green"]};'
        f'letter-spacing:.15em;text-transform:uppercase;margin-bottom:4px">Macro-Cycle 2026</div>',
        unsafe_allow_html=True,
    )
    _render_macro_cycle()
