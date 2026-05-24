from __future__ import annotations

import datetime

import streamlit as st

from src.app.components import CHART_COLORS, GRAY, MODE_COLORS, PALETTE, TRANSPARENT
from src.database.connection import db_session

# ── Jalons stratégiques ───────────────────────────────────────────────────────

_JALONS = [
    {
        "label": "Inscription TRC",
        "date": datetime.date(2026, 6, 1),
        "pilier": "VIGUEUR",
        "detail": "Tout Rennes Court 10km — ouverture inscriptions",
    },
    {
        "label": "Départ GR20",
        "date": datetime.date(2026, 7, 1),
        "pilier": "VIGUEUR",
        "detail": "Traversée < 6 jours · sac 10 kg",
    },
    {
        "label": "Début FMIR",
        "date": datetime.date(2026, 7, 15),
        "pilier": "RÉSERVE",
        "detail": "Formation Militaire Initiale de Réserviste · 11e RAMa",
    },
    {
        "label": "Tout Rennes Court",
        "date": datetime.date(2026, 10, 6),
        "pilier": "VIGUEUR",
        "detail": "Objectif Sub 35' · 17,1 km/h",
    },
    {
        "label": "Diplôme GI UTC",
        "date": datetime.date(2028, 8, 31),
        "pilier": "LOGOS",
        "detail": "Master Génie Informatique · UTC Compiègne",
    },
]

_PILIER_COLORS = {
    "VIGUEUR": PALETTE["blue_green"],
    "RÉSERVE": PALETTE["amber"],
    "LOGOS": PALETTE["sky_blue"],
}

# ── Pentagone ─────────────────────────────────────────────────────────────────

_TARGETS = {"FORGE": 1200.0, "LOGOS": 7.0, "VIGUEUR": 5.0, "RÉSONNANCE": 7.0}
_N_WEEKS_MEDIAN = 4


def _med(vals: list) -> float:
    s = sorted(v for v in vals if v is not None)
    if not s:
        return 0.0
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def _get_median_pentagon() -> dict[str, float] | None:
    today = datetime.date.today().isoformat()
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT ok_lecture, ok_deep_focus, ok_ecran,
                   ok_seances, ok_pas, ok_ctl_delta, ok_sommeil_hrv,
                   ok_social, score_semaine
            FROM v_score_semaine
            WHERE week_start <= ?
            ORDER BY week_start DESC LIMIT ?
        """,
            (today, _N_WEEKS_MEDIAN),
        ).fetchall()

    if len(rows) < _N_WEEKS_MEDIAN:
        return None

    logos = [100.0 * (r["ok_lecture"] + r["ok_deep_focus"] + r["ok_ecran"]) / 3 for r in rows]
    vigueur = [
        100.0 * (r["ok_seances"] + r["ok_pas"] + r["ok_ctl_delta"] + r["ok_sommeil_hrv"]) / 4
        for r in rows
    ]
    reson = [100.0 * r["ok_social"] for r in rows]
    systeme = [float(r["score_semaine"] or 0) for r in rows]

    return {
        "FORGE": 0.0,
        "LOGOS": round(_med(logos), 1),
        "VIGUEUR": round(_med(vigueur), 1),
        "RÉSONNANCE": round(_med(reson), 1),
        "SYSTÈME": round(_med(systeme), 1),
    }


def _pentagon_scores(cw: dict) -> dict[str, float]:
    focus = min((cw.get("deep_focus_min") or 0) / _TARGETS["FORGE"] * 100, 100)
    logos = min((cw.get("sessions_lecture") or 0) / _TARGETS["LOGOS"] * 100, 100)
    vigeur = min((cw.get("sessions_sport") or 0) / _TARGETS["VIGUEUR"] * 100, 100)
    reson = min((cw.get("nuits_bonne_recup") or 0) / _TARGETS["RÉSONNANCE"] * 100, 100)
    systeme = float(cw.get("friction_score") or 0)
    return {
        "FORGE": round(focus, 1),
        "LOGOS": round(logos, 1),
        "VIGUEUR": round(vigeur, 1),
        "RÉSONNANCE": round(reson, 1),
        "SYSTÈME": round(systeme, 1),
    }


# ── Red Flags ─────────────────────────────────────────────────────────────────


def _detect_red_flags() -> list[tuple[str, str]]:
    flags: list[tuple[str, str]] = []
    with db_session() as conn:
        weeks_no_habits = conn.execute("""
            SELECT sa.week_start FROM semaines_audit sa
            LEFT JOIN habitude_logs hl ON hl.semaine_id = sa.id
            WHERE hl.id IS NULL ORDER BY sa.week_start DESC LIMIT 2
        """).fetchall()
        if len(weeks_no_habits) >= 2:
            flags.append(("error", "2 semaines consécutives sans log d'habitudes."))
        last_sport = conn.execute(
            "SELECT sessions_sport FROM semaines_audit WHERE sessions_sport IS NOT NULL ORDER BY week_start DESC LIMIT 1"
        ).fetchone()
        if last_sport and last_sport["sessions_sport"] == 0:
            flags.append(("warning", "Aucune session de sport la semaine passée."))
        low_score = conn.execute(
            "SELECT week_start, friction_score FROM semaines_audit WHERE friction_score IS NOT NULL ORDER BY week_start DESC LIMIT 2"
        ).fetchall()
        if len(low_score) >= 2 and all(r["friction_score"] < 33 for r in low_score):
            flags.append(("error", "2 semaines consécutives sous 33/100 — revoir les priorités."))
    return flags


# ── Analyse hebdomadaire ──────────────────────────────────────────────────────

_BAR_COLORS = {
    "LOGOS": PALETTE["sky_blue"],
    "VIGUEUR": PALETTE["blue_green"],
    "FORGE": PALETTE["amber"],
    "RÉSONNANCE": "#b84c8e",
    "SYSTÈME": GRAY,
}
_DAY_FR = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]


def _render_weekly_analysis() -> None:
    with db_session() as conn:
        weeks = conn.execute("""
            SELECT sa.id, sa.week_label, sa.week_start
            FROM semaines_audit sa
            WHERE EXISTS (SELECT 1 FROM habitude_logs hl WHERE hl.semaine_id = sa.id)
            ORDER BY sa.week_start DESC LIMIT 52
        """).fetchall()

    if not weeks:
        st.info("Aucune semaine avec logs disponible.")
        return

    week_map = {w["id"]: dict(w) for w in weeks}
    selected_id = st.selectbox(
        "Semaine",
        options=[w["id"] for w in weeks],
        format_func=lambda x: week_map[x]["week_label"],
        key="analyse_week_sel",
    )

    week_start = datetime.date.fromisoformat(week_map[selected_id]["week_start"])
    day_isos = [(week_start + datetime.timedelta(days=i)).isoformat() for i in range(7)]

    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT date_log, bonne_recup_8h9h, deep_focus_90min, lecture_10min,
                   sport_marche_45min, jeune_intermittent
            FROM habitude_logs WHERE semaine_id = ?
            ORDER BY date_log
        """,
            (selected_id,),
        ).fetchall()
        score_row = conn.execute(
            "SELECT * FROM v_score_semaine WHERE id = ?", (selected_id,)
        ).fetchone()

    by_date = {r["date_log"]: dict(r) for r in rows}

    stacks: dict[str, list[float]] = {p: [] for p in _BAR_COLORS}
    for d in day_isos:
        log = by_date.get(d)
        if log:
            stacks["LOGOS"].append((log["deep_focus_90min"] + log["lecture_10min"]) / 2.0)
            stacks["VIGUEUR"].append(float(log["sport_marche_45min"]))
            stacks["FORGE"].append(float(log["jeune_intermittent"]))
            stacks["RÉSONNANCE"].append(float(log["bonne_recup_8h9h"]))
            stacks["SYSTÈME"].append(1.0)
        else:
            for p in stacks:
                stacks[p].append(0.0)

    try:
        import plotly.graph_objects as go

        fig = go.Figure()
        for pilier, values in stacks.items():
            fig.add_trace(
                go.Bar(
                    name=pilier,
                    x=_DAY_FR,
                    y=values,
                    marker_color=_BAR_COLORS[pilier],
                    marker_line_width=0,
                    opacity=0.88,
                )
            )
        fig.update_layout(
            barmode="stack",
            paper_bgcolor=TRANSPARENT,
            plot_bgcolor=TRANSPARENT,
            font_family="Satoshi",
            font_color=PALETTE["sky_blue"],
            font_size=12,
            legend=dict(
                orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=11)
            ),
            height=260,
            margin=dict(l=20, r=20, t=50, b=10),
            yaxis=dict(
                range=[0, 5],
                showgrid=True,
                gridcolor=PALETTE["sky_blue"],
                color=PALETTE["sky_blue"],
                tickvals=[1, 2, 3, 4, 5],
            ),
            xaxis=dict(color=PALETTE["sky_blue"]),
        )
        st.plotly_chart(fig, use_container_width=True)
    except ImportError:
        st.info("Plotly requis pour le graphique.")

    logs_list = list(by_date.values())
    focus_sum = sum(log["deep_focus_90min"] for log in logs_list)
    lecture_sum = sum(log["lecture_10min"] for log in logs_list)
    sport_sum = sum(log["sport_marche_45min"] for log in logs_list)
    jeune_sum = sum(log["jeune_intermittent"] for log in logs_list)
    recup_sum = sum(log["bonne_recup_8h9h"] for log in logs_list)
    logged_n = len(logs_list)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("LOGOS", f"Focus {focus_sum}/7", f"Lecture {lecture_sum}/7")
    c2.metric("VIGUEUR", f"Sport {sport_sum}/7")
    c3.metric("FORGE", f"Jeûne {jeune_sum}/7")
    c4.metric("RÉSONNANCE", f"Récup {recup_sum}/7")
    c5.metric("SYSTÈME", f"{logged_n}/7 jours loggués")

    if score_row:
        sr = dict(score_row)
        st.caption(
            f"Score semaine : **{sr['score_semaine']:.0f}/100** — "
            f"Entraîn. {sr['entrainement_min']:.0f} min · "
            f"Pas {int(sr['pas_total'])} · "
            f"Écran dist. {sr['screen_distraction_min']:.0f} min · "
            f"CTL Δ {sr['ctl_delta'] or '—'}"
        )


# ── Historique ────────────────────────────────────────────────────────────────


def _render_history() -> None:
    with db_session() as conn:
        rows = conn.execute("""
            SELECT sa.week_label, sa.mode_actif, sa.friction_score,
                   sa.deep_focus_min, sa.sessions_sport, sa.nuits_bonne_recup,
                   ROUND(AVG(vp.pct), 0) AS adherence_pct
            FROM semaines_audit sa
            LEFT JOIN v_progression_quotidienne vp ON vp.semaine_id = sa.id
            GROUP BY sa.id ORDER BY sa.week_start DESC LIMIT 13
        """).fetchall()
    if not rows:
        return
    try:
        import pandas as pd

        df = pd.DataFrame([dict(r) for r in rows]).rename(
            columns={
                "week_label": "Semaine",
                "mode_actif": "Mode",
                "friction_score": "Friction",
                "deep_focus_min": "Focus (min)",
                "sessions_sport": "Sport",
                "nuits_bonne_recup": "Récup",
                "adherence_pct": "Adhésion %",
            }
        )
        st.dataframe(df, use_container_width=True, hide_index=True)
    except Exception:
        for r in rows:
            st.text(f"{r['week_label']} | F:{r['friction_score']} | {r['deep_focus_min']}min")


# ── Calendrier / Emploi du temps ──────────────────────────────────────────────

_PRIO_COLORS = {
    1: "#e74c3c",
    2: "#e67e22",
    3: PALETTE["sky_blue"],
    4: PALETTE["blue_green"],
    5: GRAY,
}


def _ensure_cal_table() -> None:
    with db_session() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS evenements_calendrier (
                id         INTEGER PRIMARY KEY,
                titre      TEXT NOT NULL,
                date_debut TEXT NOT NULL,
                date_fin   TEXT,
                source     TEXT NOT NULL DEFAULT 'import',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(titre, date_debut, source)
            )
        """)


def _import_ics(file) -> int:
    """Parse ICS, stocke en base. Retourne le nombre d'événements insérés."""
    try:
        import icalendar  # type: ignore
    except ImportError:
        st.error("`pip install icalendar` requis pour l'import ICS.")
        return 0
    try:
        _ensure_cal_table()
        cal = icalendar.Calendar.from_ical(file.read())
        rows: list[tuple] = []
        for component in cal.walk():
            if component.name == "VEVENT":
                dtstart = component.get("dtstart")
                summary = str(component.get("summary", "")).strip()
                if not (dtstart and summary):
                    continue
                start = dtstart.dt
                if hasattr(start, "date"):
                    start = start.date()
                dtend = component.get("dtend")
                end_str = None
                if dtend:
                    end = dtend.dt
                    if hasattr(end, "date"):
                        end = end.date()
                    end_str = end.isoformat()
                rows.append((summary, start.isoformat(), end_str))
        with db_session() as conn:
            conn.execute("DELETE FROM evenements_calendrier WHERE source = 'ics'")
            conn.executemany(
                "INSERT OR IGNORE INTO evenements_calendrier (titre, date_debut, date_fin, source)"
                " VALUES (?, ?, ?, 'ics')",
                rows,
            )
        return len(rows)
    except Exception as exc:
        st.error(f"Erreur import ICS : {exc}")
        return 0


def _import_csv(file) -> int:
    """Parse CSV, stocke en base. Retourne le nombre d'événements insérés."""
    try:
        import pandas as pd

        df = pd.read_csv(file)
        date_col = next((c for c in df.columns if "date" in c.lower()), None)
        title_col = next(
            (
                c
                for c in df.columns
                if any(k in c.lower() for k in ("titre", "title", "nom", "name", "summary"))
            ),
            None,
        )
        if not date_col or not title_col:
            st.error("CSV doit avoir des colonnes 'date' et 'titre' (ou 'title').")
            return 0
        _ensure_cal_table()
        rows: list[tuple] = []
        for _, row in df.iterrows():
            try:
                date_str = str(row[date_col])[:10]
                title_str = str(row[title_col]).strip()
                if title_str and date_str:
                    rows.append((title_str, date_str, None))
            except Exception:
                continue
        with db_session() as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO evenements_calendrier (titre, date_debut, date_fin, source)"
                " VALUES (?, ?, ?, 'csv')",
                rows,
            )
        return len(rows)
    except Exception as exc:
        st.error(f"Erreur import CSV : {exc}")
        return 0


def _render_events_table(events: list[dict]) -> None:
    if not events:
        st.info("Aucun événement à afficher.")
        return
    import pandas as pd

    rows = [
        {"Événement": e["title"], "Date": e["start"]}
        for e in sorted(events, key=lambda x: x["start"])
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _render_calendar_tab() -> None:
    today = datetime.date.today()
    _ensure_cal_table()

    # Jalons → events
    events: list[dict] = []
    for j in _JALONS:
        if (j["date"] - today).days >= -14:
            events.append(
                {
                    "title": j["label"],
                    "start": j["date"].isoformat(),
                    "color": _PILIER_COLORS.get(j["pilier"], PALETTE["sky_blue"]),
                    "textColor": "white",
                }
            )

    # Tâches + objectifs depuis la DB
    with db_session() as conn:
        taches_rows = conn.execute("""
            SELECT t.id, t.titre, t.date_echeance, t.priorite, o.pilier
            FROM taches t
            LEFT JOIN objectifs o ON t.objectif_id = o.id
            WHERE t.statut IN ('todo', 'en_cours') AND t.date_echeance IS NOT NULL
            ORDER BY t.date_echeance
        """).fetchall()
        objectifs_rows = conn.execute(
            "SELECT id, titre, pilier FROM objectifs WHERE statut = 'actif' ORDER BY pilier, titre"
        ).fetchall()
        imported_rows = conn.execute(
            "SELECT titre, date_debut FROM evenements_calendrier ORDER BY date_debut"
        ).fetchall()
        n_imported = len(imported_rows)

    for t in taches_rows:
        events.append(
            {
                "title": t["titre"],
                "start": t["date_echeance"],
                "color": _PRIO_COLORS.get(t["priorite"], PALETTE["sky_blue"]),
                "textColor": "white",
            }
        )
    for r in imported_rows:
        events.append(
            {
                "title": r["titre"],
                "start": r["date_debut"],
                "color": PALETTE["amber"],
                "textColor": "white",
            }
        )

    col_cal, col_side = st.columns([2.2, 1], gap="medium")

    with col_cal:
        try:
            from streamlit_calendar import calendar as st_calendar  # type: ignore

            opts = {
                "editable": "false",
                "navLinks": "true",
                "selectable": "true",
                "headerToolbar": {
                    "left": "today prev,next",
                    "center": "title",
                    "right": "dayGridMonth,timeGridWeek,listMonth",
                },
                "initialView": "dayGridMonth",
                "height": 560,
            }
            custom_css = (
                ".fc-event-title { font-size: .82rem; }.fc-col-header-cell { font-weight: 600; }"
            )
            st_calendar(events=events, options=opts, custom_css=custom_css, key="cal_main")
        except ImportError:
            st.info("`pip install streamlit-calendar` pour la vue graphique")
            _render_events_table(events)
        except Exception as exc:
            st.error(f"Calendrier : {exc}")
            _render_events_table(events)

    with col_side:
        with st.expander("+ Ajouter une tâche", expanded=True):
            with st.form("cal_add_task"):
                titre = st.text_input("Titre")
                date_ech = st.date_input(
                    "Échéance", today + datetime.timedelta(days=7), key="cal_task_date"
                )
                priorite = st.select_slider("Priorité", options=[1, 2, 3, 4, 5], value=3)
                obj_options: dict[str, int | None] = {"— Sans objectif": None}
                obj_options.update(
                    {f"{o['pilier']} — {o['titre']}": o["id"] for o in objectifs_rows}
                )
                obj_sel = st.selectbox("Objectif lié", list(obj_options.keys()))
                if st.form_submit_button("Créer", use_container_width=True):
                    if titre.strip():
                        with db_session() as conn:
                            conn.execute(
                                "INSERT INTO taches (titre, objectif_id, priorite, statut, date_echeance)"
                                " VALUES (?, ?, ?, 'todo', ?)",
                                (
                                    titre.strip(),
                                    obj_options[obj_sel],
                                    priorite,
                                    date_ech.isoformat(),
                                ),
                            )
                        st.success(f"✓ « {titre.strip()} »")
                        st.rerun()
                    else:
                        st.error("Titre requis.")

        with st.expander("Import calendrier"):
            st.markdown("**Fichier .ics** (Google Cal · Outlook · Apple Cal)")
            ics_file = st.file_uploader(
                "ICS", type=["ics"], label_visibility="collapsed", key="cal_ics_upload"
            )
            if ics_file is not None:
                if st.button(
                    "Valider import ICS", key="cal_validate_ics", use_container_width=True
                ):
                    n = _import_ics(ics_file)
                    if n:
                        st.success(f"{n} événement(s) importé(s) en base.")
                        st.rerun()

            st.markdown("**CSV** (colonnes : date, titre)")
            csv_file = st.file_uploader(
                "CSV", type=["csv"], label_visibility="collapsed", key="cal_csv_upload"
            )
            if csv_file is not None:
                if st.button(
                    "Valider import CSV", key="cal_validate_csv", use_container_width=True
                ):
                    n = _import_csv(csv_file)
                    if n:
                        st.success(f"{n} événement(s) CSV importé(s) en base.")
                        st.rerun()

            if n_imported:
                st.caption(f"{n_imported} événement(s) en base")
                if st.button("Effacer tous les imports", key="cal_clear_import"):
                    with db_session() as conn:
                        conn.execute("DELETE FROM evenements_calendrier")
                    st.rerun()

        with st.expander("Synchro API — clés requises"):
            st.markdown("""
**Google Calendar**
1. [console.cloud.google.com](https://console.cloud.google.com) → New project
2. APIs & Services → Enable **Google Calendar API**
3. Credentials → **OAuth 2.0 Client ID** (type Desktop)
4. Télécharger `credentials.json` dans le projet
5. Env : `GOOGLE_CREDENTIALS_PATH=./credentials.json`

**Outlook / Microsoft 365**
1. [portal.azure.com](https://portal.azure.com) → App registrations → New
2. API permissions → Microsoft Graph → **Calendars.Read**
3. Env : `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_CLIENT_SECRET`

**Apple Calendar / iCloud**
Export `.ics` depuis Calendrier → Fichier → Exporter *(import fichier seulement)*
""")


# ── Rendu principal ───────────────────────────────────────────────────────────


def render(current_week: dict | None) -> None:
    st.header("JOURNAL DE BORD")

    # ── Jalons à venir ────────────────────────────────────────────────────────
    # today = datetime.date.today()
    # upcoming = [j for j in _JALONS if (j["date"] - today).days >= 0]

    # if upcoming:
    #    cols = st.columns(min(len(upcoming), 4))
    #    for i, j in enumerate(upcoming[:4]):
    #        days = (j["date"] - today).days
    #        color = _PILIER_COLORS.get(j["pilier"], PALETTE["sky_blue"])
    #        with cols[i]:
    #            st.metric(j["label"], f"{days} j")
    #            st.markdown(
    #               f'<span style="font-size:.75rem;color:{color};">'
    #                f'{j["pilier"]} · {j["date"].isoformat()}</span>',
    #                unsafe_allow_html=True,
    #            )
    #            st.caption(j["detail"])

    if not current_week:
        st.markdown("---")
        st.warning("Aucune semaine d'audit active. Enregistrez un log pour initialiser.")
        return

    # ── Mode + semaine ────────────────────────────────────────────────────────
    mode = current_week.get("mode_actif") or "UTC"
    mode_color = MODE_COLORS.get(mode, PALETTE["blue_green"])
    st.markdown("---")
    col_b, col_l = st.columns([1, 6])
    with col_b:
        st.markdown(
            f'<span style="background:{mode_color};color:white;padding:4px 14px;'
            f'border-radius:20px;font-size:.85rem;font-weight:600;">MODE {mode}</span>',
            unsafe_allow_html=True,
        )
    with col_l:
        st.markdown(f"**{current_week['week_label']}**")

    # ── Pentagone ─────────────────────────────────────────────────────────────
    median_scores = _get_median_pentagon()
    if median_scores:
        scores = median_scores
        pentagon_label = f"Médiane — {_N_WEEKS_MEDIAN} dernières semaines"
    else:
        scores = _pentagon_scores(current_week)
        pentagon_label = "Semaine courante"

    energy = round(sum(scores.values()) / len(scores), 1)

    col_radar, col_right = st.columns([1.4, 1], gap="large")

    with col_radar:
        st.caption(pentagon_label)
        try:
            import plotly.graph_objects as go

            axes = list(scores.keys()) + [list(scores.keys())[0]]
            vals = list(scores.values()) + [list(scores.values())[0]]
            fig = go.Figure()
            fig.add_trace(
                go.Scatterpolar(
                    r=[100] * len(axes),
                    theta=axes,
                    fill="toself",
                    fillcolor=CHART_COLORS["target_fill"],
                    line=dict(color=CHART_COLORS["target_line"], width=1, dash="dot"),
                    hoverinfo="skip",
                )
            )
            fig.add_trace(
                go.Scatterpolar(
                    r=vals,
                    theta=axes,
                    fill="toself",
                    fillcolor=CHART_COLORS["score_fill"],
                    line=dict(color=CHART_COLORS["score_line"], width=2.5),
                    hovertemplate="%{theta} : %{r:.0f}%<extra></extra>",
                )
            )
            fig.update_layout(
                polar=dict(
                    radialaxis=dict(visible=True, range=[0, 100], showticklabels=False),
                    angularaxis=dict(tickfont=dict(size=12, color=PALETTE["sky_blue"])),
                    bgcolor=TRANSPARENT,
                ),
                paper_bgcolor=TRANSPARENT,
                font_family="Satoshi",
                font_color=PALETTE["sky_blue"],
                font_size=12,
                showlegend=False,
                height=310,
                margin=dict(l=40, r=40, t=30, b=10),
            )
            st.plotly_chart(fig, use_container_width=True)
        except ImportError:
            st.info("Plotly requis pour le radar.")

    with col_right:
        label = "Score médian" if median_scores else "Énergie Système"
        st.markdown(f"**{label}**")
        st.metric("Score global", f"{energy:.0f} / 100")
        st.progress(int(energy))
        st.markdown("---")
        for pilier, score in scores.items():
            st.markdown(f"**{pilier}** — {score:.0f}%")

    # ── Alertes ───────────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### Alertes Système")
    flags = _detect_red_flags()
    if flags:
        for level, msg in flags:
            (st.error if level == "error" else st.warning)(msg)
    else:
        score = current_week.get("friction_score") or 0
        if score < 33:
            st.error(f"Semaine difficile — Score système : {score:.0f}/100")
        elif score < 67:
            st.warning(f"Semaine correcte — Score système : {score:.0f}/100")
        else:
            st.success(f"Semaine solide — Score système : {score:.0f}/100")

    st.markdown("---")
    tab_analyse, tab_histo, tab_cal = st.tabs(
        ["Analyse semaine", "Historique 13S", "Emploi du temps"]
    )
    with tab_analyse:
        _render_weekly_analysis()
    with tab_histo:
        _render_history()
    with tab_cal:
        _render_calendar_tab()
