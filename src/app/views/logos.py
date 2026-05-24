from __future__ import annotations

import streamlit as st

from src.app.components import PALETTE
from src.database.connection import db_session

# ─────────────────────────────────────────────────────────────────────────────
# DONNÉES STATIQUES
# ─────────────────────────────────────────────────────────────────────────────

# ── GPA ───────────────────────────────────────────────────────────────────────

_GPA = {
    "TC": {"gpa": 3.63, "uvs": 22},
    "GI": {"gpa": 4.00, "uvs": 6},
    "Global": {"gpa": 3.71, "uvs": 28},
    "Cible": {"gpa": 4.50, "uvs": 60},  # nombre total UVs diplôme estimé
}

# ── Compétences GI — Référentiel C1–C7 ───────────────────────────────────────

_COMPETENCES = {
    "C1 — Concevoir la solution logicielle d'un système informatique": {
        "C1-1 Modéliser et décrire le comportement d'un SI": ["AC02", "AI01", "AI15"],
        "C1-2 Maîtriser les paradigmes de programmation": ["AI01", "AI02", "AI14"],
        "C1-3 Architecturer un système logiciel": ["AI04", "AI12"],
    },
    "C2 — Développer une application informatique": {
        "C2-1 Coder une application dans au moins 2 langages": ["AI01", "AI02"],
        "C2-2 Tester et valider son code": ["AI03", "AI05"],
    },
    "C3 — Gérer les données d'un système d'information": {
        "C3-1 Concevoir et exploiter une BDD relationnelle": ["AI04", "NF06"],
        "C3-2 Maîtriser les flux de données": ["AI04"],
    },
    "C4 — Concevoir et administrer les réseaux et systèmes": {
        "C4-1 Configurer et sécuriser un réseau": ["SR01", "SR02"],
        "C4-2 Administrer des services réseau": ["SR03"],
    },
    "C5 — Manager un projet informatique": {
        "C5-1 Planifier et piloter un projet": ["LE11", "LE12"],
        "C5-2 Travailler en équipe projet": ["LE11"],
    },
    "C6 — Travailler dans un contexte international": {
        "C6-1 Communiquer en anglais technique": ["ANG"],
        "C6-2 Mobilité internationale": ["P25 Slovaquie"],
    },
    "C7 — Agir avec responsabilité professionnelle": {
        "C7-1 Éthique numérique et RGPD": ["LE12", "AI15"],
        "C7-2 Sécurité informatique": ["SR02", "AI15"],
    },
}

_TRANSVERSE = {
    "T1 — Maîtrise disciplinaire et scientifique": ["Math, physique, informatique fondamentale"],
    "T2 — Dimension humaine et sociale": ["SH (SC, SY, LA…)"],
    "T3 — Dimension entrepreneuriale": ["LE11, LE12, stage entreprise"],
    "T4 — Dimension internationale": ["ANG, P25 Slovaquie, options bilingues"],
}

# ── Plan de Carrière — Roadmap 2026–2028 ──────────────────────────────────────

_ROADMAP = [
    {
        "Séq.": "S1–S5",
        "Période": "2023–2025",
        "Lieu": "UTC / Alternance",
        "Activité": "Tronc commun + stages",
        "Type": "Études",
    },
    {
        "Séq.": "S6–S9",
        "Période": "2025–2026",
        "Lieu": "UTC / Entreprise",
        "Activité": "Spécialité GI — Alternance",
        "Type": "Études",
    },
    {
        "Séq.": "S10",
        "Période": "Juil–Août 2026",
        "Lieu": "Rennes / UTC",
        "Activité": "Hack Admin (démarches ESR) + FMIR 11e RAMa",
        "Type": "Militaire",
    },
    {
        "Séq.": "S11–S20",
        "Période": "2026–2027",
        "Lieu": "UTC / Alternance",
        "Activité": "GI approfondissement — IA embarquée, robotique",
        "Type": "Études",
    },
    {
        "Séq.": "S21–S25",
        "Période": "2027–2028",
        "Lieu": "UTC / Alternance",
        "Activité": "Projet de fin d'études + missions réserviste",
        "Type": "Études + Militaire",
    },
    {
        "Séq.": "S26",
        "Période": "Août 2028",
        "Lieu": "UTC",
        "Activité": "Diplôme Master GI",
        "Type": "Jalons",
    },
    {
        "Séq.": "Post",
        "Période": "2028+",
        "Lieu": "Europe / France",
        "Activité": "Option Suède / Helsing / Thales — IA Défense",
        "Type": "Carrière",
    },
]

_COMPETENCES_CLES = {
    "Ingénierie Critique": [
        "C++ / CUDA / Jetson",
        "ROS 2 (Robotique)",
        "Vision Computer (OpenCV)",
        "Systèmes embarqués",
        "MLOps / IA embarquée",
    ],
    "Commandement & Stratégie": [
        "MEDO (Méthode de planification)",
        "SME (Système de Management)",
        "Leadership ESR / Réserve opérationnelle",
        "Gestion de crise",
    ],
}

_CERTIFICATIONS = [
    {"Certification": "Télépilote drone", "Statut": "À obtenir", "Horizon": "2027"},
    {"Certification": "Permis hauturier", "Statut": "À obtenir", "Horizon": "2027"},
    {"Certification": "PPL (Pilote privé)", "Statut": "À obtenir", "Horizon": "2028"},
    {"Certification": "Brevet réserviste", "Statut": "En cours", "Horizon": "2026"},
]

_RISQUES = [
    {
        "Risque": "Burnout",
        "Probabilité": "Modérée",
        "Impact": "Élevé",
        "Atténuation": "à documenter",
    },
    {
        "Risque": "Dilemme Éthique",
        "Probabilité": "Faible",
        "Impact": "Élevé",
        "Atténuation": "à documenter",
    },
    {
        "Risque": "Enquête de sécurité",
        "Probabilité": "Faible",
        "Impact": "Critique",
        "Atténuation": "à documenter",
    },
    {
        "Risque": "Classement PMS",
        "Probabilité": "Faible",
        "Impact": "Modéré",
        "Atténuation": "à documenter",
    },
]

# ── Veille ────────────────────────────────────────────────────────────────────

_VEILLE = {
    "Géopolitique & Défense": [
        ("Le Grand Continent", "Revue géopolitique européenne"),
        ("IRIS", "Institut de Recherche Stratégique"),
        ("Diploweb", "Géopolitique & relations internationales"),
        ("Opex360", "Actualité militaire française"),
    ],
    "IA, Robotique & Sciences": [
        ("The Rundown AI", "Newsletter IA quotidienne"),
        ("Polytechnique Insights", "Science appliquée & ingénierie"),
        ("ScienceÉtonnante", "Vulgarisation scientifique"),
        ("Futura Sciences", "Veille technologique grand public"),
    ],
    "Finance Personnelle": [
        ("Snowball", "Finance personnelle & investissement"),
        ("Plan Cash", "Budget & épargne francophone"),
    ],
    "Sport & Performance": [
        ("Sci-Sport", "Science de l'entraînement"),
        ("Science de l'entraînement", "Périodisation et programmation"),
    ],
    "Divers": [
        ("Artips", "Culture artistique quotidienne"),
        ("The Conversation", "Articles académiques accessibles"),
    ],
}


# ─────────────────────────────────────────────────────────────────────────────
# ONGLET CURSUS UTC
# ─────────────────────────────────────────────────────────────────────────────


def _tab_utc() -> None:
    st.markdown("### Cursus UTC — Génie Informatique")
    st.caption("Situation au 1er février 2026")

    # GPA KPIs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("GPA Tronc Commun", f"{_GPA['TC']['gpa']:.2f}", delta=f"{_GPA['TC']['uvs']} UVs")
    c2.metric("GPA Spécialité GI", f"{_GPA['GI']['gpa']:.2f}", delta=f"{_GPA['GI']['uvs']} UVs")
    c3.metric("GPA Global", f"{_GPA['Global']['gpa']:.2f}", delta=f"{_GPA['Global']['uvs']} UVs")
    c4.metric(
        "Cible GPA",
        f"{_GPA['Cible']['gpa']:.2f}",
        delta=f"{_GPA['Global']['gpa'] - _GPA['Cible']['gpa']:+.2f} écart",
    )

    st.markdown("---")

    # UV table from DB
    st.markdown("#### Historique des UVs validées")
    with db_session() as conn:
        has_table = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='cours_utc'"
        ).fetchone()
        if has_table:
            rows = conn.execute(
                "SELECT semestre, code, intitule, type_uv, credits, note FROM cours_utc ORDER BY semestre DESC, code"
            ).fetchall()
        else:
            rows = []

    if rows:
        try:
            import pandas as pd

            df = pd.DataFrame([dict(r) for r in rows]).rename(
                columns={
                    "semestre": "Semestre",
                    "code": "UV",
                    "intitule": "Intitulé",
                    "type_uv": "Type",
                    "credits": "Crédits",
                    "note": "Note",
                }
            )
            st.dataframe(df, use_container_width=True, hide_index=True)
            st.caption(f"Total crédits : {df['Crédits'].sum():.0f}")
        except Exception:
            for r in rows:
                st.text(f"{r['semestre']} | {r['code']} | {r['intitule']} | {r['note']}")
    else:
        st.info(
            "Table `cours_utc` vide. Initialisez la base avec `python main.py init-db` puis importez vos UVs."
        )
        st.caption("Semesters connus : A23 · AP24 · BA24 · P25 (Échange Slovaquie) · A25")

    st.markdown("---")

    # Référentiel C1–C7
    st.markdown("#### Référentiel de compétences GI — Blocs C1 à C7")
    for bloc, sous_comps in _COMPETENCES.items():
        with st.expander(bloc):
            for sc_label, uvs in sous_comps.items():
                col_sc, col_uv = st.columns([2, 1])
                col_sc.markdown(f"· {sc_label}")
                col_uv.markdown(
                    f'<span style="color:{PALETTE["blue_green"]};font-size:.8rem;">'
                    f"{' · '.join(uvs)}</span>",
                    unsafe_allow_html=True,
                )

    st.markdown("---")
    st.markdown("#### Référentiel transverse (4 blocs)")
    for t_bloc, examples in _TRANSVERSE.items():
        st.markdown(f"**{t_bloc}**")
        st.caption(", ".join(examples))


# ─────────────────────────────────────────────────────────────────────────────
# ONGLET PLAN DE CARRIÈRE
# ─────────────────────────────────────────────────────────────────────────────


def _tab_carriere() -> None:
    st.markdown("### Plan de Carrière — Feuille de Route Intégrée 2026–2028")

    # Timeline
    try:
        import pandas as pd

        df_road = pd.DataFrame(_ROADMAP)
        st.dataframe(df_road, use_container_width=True, hide_index=True)
    except Exception:
        for r in _ROADMAP:
            st.text(f"{r['Séq.']:<8} {r['Période']:<18} {r['Activité']}")

    st.markdown("---")

    # Compétences clés
    st.markdown("#### Cartographie des compétences cibles")
    col_ing, col_cmd = st.columns(2, gap="large")
    for col, (domain, skills) in zip([col_ing, col_cmd], _COMPETENCES_CLES.items(), strict=False):
        with col:
            color = PALETTE["blue_green"] if "Ingénierie" in domain else PALETTE["amber"]
            st.markdown(
                f'<div style="border-left:3px solid {color};padding:8px 14px;">'
                f"<strong>{domain}</strong></div>",
                unsafe_allow_html=True,
            )
            for s in skills:
                st.markdown(f"&nbsp;&nbsp;· {s}")

    st.markdown("---")

    # Certifications
    st.markdown("#### Certifications")
    try:
        import pandas as pd

        df_cert = pd.DataFrame(_CERTIFICATIONS)
        st.dataframe(df_cert, use_container_width=True, hide_index=True)
    except Exception:
        for c in _CERTIFICATIONS:
            st.text(f"{c['Certification']:<30} {c['Statut']:<15} {c['Horizon']}")

    st.markdown("---")

    # Matrice des risques
    st.markdown("#### Matrice d'analyse des risques")
    try:
        import pandas as pd

        df_risk = pd.DataFrame(_RISQUES)
        st.dataframe(df_risk, use_container_width=True, hide_index=True)
    except Exception:
        for r in _RISQUES:
            st.text(f"{r['Risque']:<25} {r['Probabilité']:<12} {r['Impact']}")


# ─────────────────────────────────────────────────────────────────────────────
# ONGLET VEILLE
# ─────────────────────────────────────────────────────────────────────────────


def _tab_veille() -> None:
    st.markdown("### Veille de Connaissances Stratégique")
    st.caption("Sources curées par domaine — mise à jour manuelle")
    st.markdown("---")

    for category, sources in _VEILLE.items():
        color = (
            PALETTE["blue_green"] if "IA" in category or "Science" in category else PALETTE["amber"]
        )
        st.markdown(
            f'<div style="border-left:3px solid {color};padding:4px 14px;margin-bottom:4px;">'
            f"<strong>{category}</strong></div>",
            unsafe_allow_html=True,
        )
        cols = st.columns(min(len(sources), 2))
        for i, (name, desc) in enumerate(sources):
            with cols[i % 2]:
                st.markdown(f"**{name}**")
                st.caption(desc)
        st.markdown("")


# ─────────────────────────────────────────────────────────────────────────────
# RENDU PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────


def render(current_week: dict | None) -> None:
    st.header("LOGOS — Connaissance & Carrière")

    tab_utc, tab_car, tab_vei = st.tabs(["Cursus UTC", "Plan de Carrière", "Veille"])

    with tab_utc:
        _tab_utc()

    with tab_car:
        _tab_carriere()

    with tab_vei:
        _tab_veille()
