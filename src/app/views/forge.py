from __future__ import annotations

import datetime
from pathlib import Path

import streamlit as st

from src.app.components import PALETTE
from src.database.connection import db_session

_ROOT = Path(__file__).resolve().parents[3]
_BUDGET_FILE = _ROOT / "data" / "budget.yaml"


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS FINANCE
# ─────────────────────────────────────────────────────────────────────────────


def _soldes_from_db() -> dict:
    """Construit le dict soldes attendu par _build_treemap depuis v_net_worth_actuel."""
    s = {
        k: 0.0
        for k in [
            "cmb_cheques",
            "cmb_lj",
            "cmb_lep",
            "rev_cheques",
            "rev_epargne",
            "rev_pocket",
            "fortuneo_pea",
            "linxea_uc",
            "linxea_fe",
        ]
    }
    try:
        with db_session() as conn:
            rows = conn.execute(
                """SELECT c.source, c.type_compte, c.classe_actif, sc.solde
                   FROM soldes_comptes sc JOIN comptes c ON sc.compte_id=c.id
                   WHERE sc.date_snapshot=(
                       SELECT MAX(date_snapshot) FROM soldes_comptes s2 WHERE s2.compte_id=sc.compte_id
                   ) AND c.actif=1"""
            ).fetchall()
        for r in rows:
            src = (r["source"] or "").lower()
            tc = (r["type_compte"] or "").lower()
            ca = r["classe_actif"] or ""
            v = float(r["solde"] or 0.0)
            if "cmb" in src:
                if "courant" in tc:
                    s["cmb_cheques"] += v
                elif "lep" in tc:
                    s["cmb_lep"] += v
                else:
                    s["cmb_lj"] += v
            elif "revolut" in src:
                if any(k in tc for k in ("epargne", "coffre", "vault")):
                    s["rev_epargne"] += v
                elif "pocket" in tc:
                    s["rev_pocket"] += v
                else:
                    s["rev_cheques"] += v
            elif "fortuneo" in src:
                s["fortuneo_pea"] += v  # especes_pea + pea → enveloppe PEA
            elif "linxea" in src:
                if ca == "fonds_euros":
                    s["linxea_fe"] += v
                else:
                    s["linxea_uc"] += v
    except Exception:
        pass
    return s


def _check_invest_mois(mois: str) -> dict:
    """Vérifie si PEA et AV ont été versés ce mois depuis semaines_audit + transactions."""
    r = {
        "pea": False,
        "av_fe": False,
        "av_uc": False,
        "pea_montant": 0.0,
        "av_montant": 0.0,
        "source": "—",
    }
    try:
        with db_session() as conn:
            # Source 1 — flags manuels dans semaines_audit
            flags = conn.execute(
                """SELECT SUM(investissement_pea) pea,
                          SUM(av_fonds_euros)     av_fe,
                          SUM(av_uc_diversifies)  av_uc
                   FROM semaines_audit WHERE week_start LIKE ?""",
                (f"{mois}%",),
            ).fetchone()
            if flags and any([flags["pea"], flags["av_fe"], flags["av_uc"]]):
                r.update(
                    {
                        "pea": bool(flags["pea"]),
                        "av_fe": bool(flags["av_fe"]),
                        "av_uc": bool(flags["av_uc"]),
                        "source": "semaines_audit",
                    }
                )

            # Source 2 — transactions catégorisées épargne/investissement
            txs = conn.execute(
                """SELECT libelle, montant FROM transactions
                   WHERE date_op LIKE ? AND categorie='epargne_investissement'""",
                (f"{mois}%",),
            ).fetchall()
            for tx in txs:
                lib = (tx["libelle"] or "").upper()
                m = abs(float(tx["montant"] or 0.0))
                if any(k in lib for k in ("FORTUNEO", "PEA", "ETF", "ISHARES")):
                    r["pea"] = True
                    r["pea_montant"] += m
                    r["source"] = "transactions"
                if any(k in lib for k in ("LINXEA", "SURAVENIR", "ASSURANCE VIE")):
                    r["av_fe"] = True
                    r["av_montant"] += m
                    r["source"] = "transactions"
    except Exception:
        pass
    return r


# ─────────────────────────────────────────────────────────────────────────────
# DONNÉES STATIQUES
# ─────────────────────────────────────────────────────────────────────────────

# ── Nano-Sentry ───────────────────────────────────────────────────────────────

_NS_WEEKS = [
    {
        "title": "Semaine 1 — Finalisation Infrastructure",
        "status": "ACCOMPLI",
        "objective": None,
        "next_step": "Lancer le premier conteneur ros-brain avec accès aux périphériques.",
        "tasks": [
            ("ns_w1_t1", "Flashage OS 64-bit (Debian 13/Trixie)", True),
            ("ns_w1_t2", "Configuration Headless (WiFi + SSH Keys)", True),
            ("ns_w1_t3", "Installation Docker et moteur de conteneurs", True),
        ],
        "notes": [],
    },
    {
        "title": "Semaine 2 — Montage & Puissance",
        "status": "EN COURS",
        "objective": "Fiabiliser l'alimentation pour éviter les reboots lors des appels de courant.",
        "next_step": None,
        "tasks": [
            ("ns_w2_t1", "Assemblage mécanique : Monter le support Pan/Tilt (Servos MG996R)", True),
            (
                "ns_w2_t2",
                "Calibrage tension : Régler le LM2596 sur 6.0V précis au multimètre",
                False,
            ),
            (
                "ns_w2_t3",
                "Circuit de puissance : Souder le condensateur 1000µF en parallèle sur la sortie 6V",
                False,
            ),
            (
                "ns_w2_t4",
                "Test de stress : Vérifier l'absence de chute de tension lors des mouvements rapides",
                False,
            ),
            (
                "ns_w2_t5",
                "Optimisation système : Activer le ZRAM (2 Go) pour éviter les crashs Docker",
                False,
            ),
        ],
        "notes": [
            (
                "Axe 1 — Le Muscle (Alimentation & Actuation)",
                "Deadline : 1er Février · Priorité : Stabilité électrique\n"
                "Les MG996R tirent jusqu'à 2A en pointe. "
                "Sans condo 1000µF → Undervoltage et CPU throttled sur le RPi.",
            ),
        ],
    },
    {
        "title": "Semaine 3 — Firmware & Vision",
        "status": "ANTICIPATION",
        "objective": "Capture fluide et pilotage bas-niveau.",
        "next_step": None,
        "tasks": [
            ("ns_w3_t1", "Branchement CSI de la Caméra v3", True),
            (
                "ns_w3_t2",
                "Flux Vidéo : Déployer le serveur MediaMTX en Docker (accélération matérielle)",
                False,
            ),
            (
                "ns_w3_t3",
                "Flashage Arduino : Sketch Serial Bridge (Protocol Firmata ou Micro-ROS)",
                False,
            ),
            (
                "ns_w3_t4",
                "Premier test de tracking : Script Python via flux RTSP pour suivre une cible",
                False,
            ),
        ],
        "notes": [
            (
                "Axe 2 — Le Cerveau & L'Oeil (Vision MediaMTX)",
                "Deadline : 22 Février · Priorité : Latence\n"
                "Ne jamais laisser OpenCV capturer le flux brut (pas de cv2.VideoCapture(0)).\n"
                "Utiliser libcamera-vid pour envoyer du H.264 compressé à MediaMTX.\n"
                "Accès Docker requis pour /dev/video0 et /dev/vchiq.",
            ),
            (
                "Axe 3 — Le Système Nerveux (Intégration & ROS 2)",
                "Deadline : 30 Mars\n"
                "Conteneur 1 (Vision) : MediaMTX (1% CPU)\n"
                "Conteneur 2 (Brain) : ROS 2 Humble + OpenCV → coordonnées Arduino via /dev/ttyACM0",
            ),
        ],
    },
]

_NS_STATUS_COLORS = {
    "ACCOMPLI": PALETTE["blue_green"],
    "EN COURS": PALETTE["amber"],
    "ANTICIPATION": PALETTE["sky_blue"],
}

# ── Réserve ───────────────────────────────────────────────────────────────────

_RESERVE_DOCS = {
    "Identité": [
        ("rsv_id_1", "Acte de naissance", True),
        ("rsv_id_2", "CNI", True),
        ("rsv_id_3", "1 Photo", True),
        ("rsv_id_4", "Permis de conduire", True),
    ],
    "Médical": [
        ("rsv_med_1", "Certificat médical d'aptitude à l'engagement ESR", False),
    ],
    "Financier & Admin": [
        ("rsv_fin_1", "Dernier avis d'imposition (salariés)", True),
        ("rsv_fin_2", "RIB", True),
    ],
    "Famille & Logement": [
        ("rsv_fam_1", "Certificat scolarité (enfants +16 ans si concerné)", True),
        ("rsv_fam_2", "Déclaration conditions logement", True),
        ("rsv_fam_3", "Attestation sur l'honneur hébergement parent", True),
        ("rsv_fam_4", "CNI Hébergeant", True),
        ("rsv_fam_5", "Justificatif domicile hébergeant", True),
    ],
    "Diplômes": [
        ("rsv_dip_1", "Copies diplômes / brevets civils et PSC1", True),
    ],
    "Candidature": [
        ("rsv_cand_1", "Demande manuscrite", True),
        ("rsv_cand_2", "Fiche renseignements contrôle élémentaire (PRIORITÉ)", True),
        ("rsv_cand_3", "Fiche renseignements", True),
        ("rsv_cand_4", "Questionnaire stupéfiant", True),
        ("rsv_cand_5", "Annexe 5 (Garde Nationale)", True),
    ],
    "Autre": [
        ("rsv_aut_1", "Carte vitale", True),
    ],
}

# ── Finance ───────────────────────────────────────────────────────────────────

_REVENUS = [
    {"Source": "Salaire net", "Montant (€)": 1109.64},
    {"Source": "APL", "Montant (€)": 178.00},
    {"Source": "Prime d'activité", "Montant (€)": 201.51},
    {"Source": "Action logement", "Montant (€)": 100.00},
    {"Source": "Tickets Resto", "Montant (€)": 189.00},
]

_BUDGET = [
    {"Catégorie": "Logement", "Montant (€)": 400.00, "% Revenus": "22.5%", "Détail": ""},
    {"Catégorie": "Vie Quotidienne", "Montant (€)": 400.00, "% Revenus": "22.5%", "Détail": ""},
    {"Catégorie": "Abonnements", "Montant (€)": 46.05, "% Revenus": "2.6%", "Détail": ""},
    {"Catégorie": "Transports", "Montant (€)": 100.00, "% Revenus": "5.6%", "Détail": ""},
    {
        "Catégorie": "Investissements",
        "Montant (€)": 832.10,
        "% Revenus": "46.8%",
        "Détail": "582.40€ ETF Monde Fortuneo + 249.70€ Linxea Suravenir 2",
    },
]

_MATELAS = [
    {
        "Compte": "CMB Livret Jeune",
        "Solde (€)": 1_600,
        "Note": "946€ (1 mois dépenses) + 654€ surplus",
    },
    {"Compte": "Revolut", "Solde (€)": 1_892, "Note": "~2 mois de dépenses courantes"},
    {"Compte": "Assurance Vie / LEP", "Solde (€)": 2_508, "Note": "Dernier recours"},
]

_DEADLINES = [
    {"Date": "01/03/2026", "Objectif": "Matelas 6 000 € FU validé", "Statut": "ACCOMPLI"},
    {
        "Date": "01/03/2027",
        "Objectif": "Budget Iron-man 1 500 € (vélo 1 000€ + équip. 500€)",
        "Statut": "À VENIR",
    },
]


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────


def _init_task_state() -> None:
    for week in _NS_WEEKS:
        for key, _, default in week["tasks"]:
            if key not in st.session_state:
                st.session_state[key] = default
    for cat_tasks in _RESERVE_DOCS.values():
        for key, _, default in cat_tasks:
            if key not in st.session_state:
                st.session_state[key] = default


def _status_badge(status: str) -> None:
    color = _NS_STATUS_COLORS.get(status, PALETTE["sky_blue"])
    st.markdown(
        f'<span style="background:{color};color:#012535;padding:3px 12px;'
        f'border-radius:14px;font-size:.78rem;font-weight:700;">{status}</span>',
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────────────────────
# ONGLET NANO-SENTRY
# ─────────────────────────────────────────────────────────────────────────────


def _tab_nano_sentry() -> None:
    st.markdown("### Nano-Sentry — Robot Pan/Tilt (RPi 5 + Arduino)")
    st.caption("Raspberry Pi 5 · Debian 13 Trixie · Docker · ROS 2 Humble · OpenCV · MediaMTX")
    st.markdown("---")

    for week in _NS_WEEKS:
        col_title, col_badge = st.columns([5, 1])
        with col_title:
            st.markdown(f"**{week['title']}**")
        with col_badge:
            _status_badge(week["status"])

        if week["objective"]:
            st.caption(f"Objectif : {week['objective']}")

        for key, label, _ in week["tasks"]:
            st.checkbox(label, key=key)

        if week["next_step"]:
            st.info(f"Prochaine étape : {week['next_step']}")

        for note_title, note_body in week["notes"]:
            st.markdown(
                f'<div style="border-left:2px solid {PALETTE["amber"]};'
                f'padding:6px 14px;margin:8px 0;font-size:.85rem;">'
                f"<strong>{note_title}</strong><br>"
                f'<span style="white-space:pre-line;">{note_body}</span></div>',
                unsafe_allow_html=True,
            )

        st.markdown("---")


# ─────────────────────────────────────────────────────────────────────────────
# ONGLET RÉSERVE
# ─────────────────────────────────────────────────────────────────────────────


def _tab_reserve() -> None:
    st.markdown("### Réserve Militaire — 11e RAMa")

    # Contacts
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["amber"]};padding:8px 14px;">'
            f"<strong>Officier de réserve</strong><br>"
            f"LOUISE Hugues<br>"
            f"Tel (mar/mer) : 02 99 39 76 03</div>",
            unsafe_allow_html=True,
        )
    with col_b:
        st.markdown(
            f'<div style="border-left:3px solid {PALETTE["blue_green"]};padding:8px 14px;">'
            f"<strong>Infirmerie</strong><br>"
            f"02 99 39 76 37<br>"
            f'<span style="font-size:.8rem;opacity:.7;">'
            f"Quartier Général Lemonnier · La Lande d'Ouée BP 32 · 35 998 RENNES Cedex 9"
            f"</span></div>",
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.error(
        "ACTION URGENTE — Certificat médical d'aptitude à l'engagement ESR : prendre RDV infirmerie au 02 99 39 76 37."
    )
    st.markdown("---")

    # Documents
    st.markdown("#### Dossier de candidature")
    total_done = sum(1 for tasks in _RESERVE_DOCS.values() for *_, done in tasks if done)
    total_all = sum(len(tasks) for tasks in _RESERVE_DOCS.values())
    st.metric(
        "Complétude", f"{total_done} / {total_all}", delta=f"{total_all - total_done} manquant(s)"
    )
    st.progress(total_done / total_all)

    st.markdown("")
    for cat, tasks in _RESERVE_DOCS.items():
        done_count = sum(1 for *_, d in tasks if d)
        st.markdown(f"**{cat}** — {done_count}/{len(tasks)}")
        cols = st.columns(min(len(tasks), 3))
        for i, (key, label, _) in enumerate(tasks):
            cols[i % 3].checkbox(label, key=key)
        st.markdown("")


# ─────────────────────────────────────────────────────────────────────────────
# ONGLET FINANCE
# ─────────────────────────────────────────────────────────────────────────────


def _tab_finance() -> None:
    st.markdown("### Finance & Souveraineté Économique")

    mois = datetime.date.today().strftime("%Y-%m")

    # ── 1. Treemap + Suivi investissements ────────────────────────────────────
    col_tree, col_invest = st.columns([2, 1], gap="large")

    with col_tree:
        st.markdown("#### Patrimoine")
        try:
            from src.collectors.finance_viz import _build_treemap

            soldes = _soldes_from_db()
            net_worth = sum(soldes.values())
            if net_worth > 0:
                st.plotly_chart(_build_treemap(soldes), use_container_width=True)
                st.caption(
                    f"Net Worth total : **{net_worth:,.2f} €** — source : v_net_worth_actuel"
                )
            else:
                st.info("Aucune donnée patrimoniale. Lancez une sync Powens ou importez vos CSV.")
        except Exception as e:
            st.warning(f"Treemap indisponible : {e}")

    with col_invest:
        st.markdown("#### Virements du mois")
        invest = _check_invest_mois(mois)

        try:
            import yaml

            budget = (
                yaml.safe_load(_BUDGET_FILE.read_text(encoding="utf-8"))
                if _BUDGET_FILE.exists()
                else {}
            )
        except Exception:
            budget = {}

        invest_postes = budget.get("depenses", {}).get("investissements", {}).get("postes", [])
        suivi = [p for p in invest_postes if p.get("suivi_mensuel")]

        if not suivi:
            st.caption("Aucun poste suivi_mensuel défini dans budget.yaml.")
        else:
            for p in suivi:
                nom = p["nom"]
                montant_cible = p["montant"]
                is_pea = "PEA" in nom.upper() or "FORTUNEO" in nom.upper()
                is_av = "AV" in nom.upper() or "LINXEA" in nom.upper()
                done = (invest["pea"] and is_pea) or (invest["av_fe"] and is_av)
                montant_reel = invest["pea_montant"] if is_pea else invest["av_montant"]
                color = PALETTE["blue_green"] if done else PALETTE["amber"]
                icon = "✓" if done else "⚠"
                detail = p.get("detail", "")
                montant_str = (
                    f"{montant_reel:,.0f} € / {montant_cible:,.0f} €"
                    if done and montant_reel
                    else f"Cible : {montant_cible:,.0f} €"
                )
                st.markdown(
                    f'<div style="border-left:3px solid {color};padding:8px 14px;'
                    f'margin-bottom:10px;border-radius:0 8px 8px 0;">'
                    f'<span style="color:{color};font-weight:700;">{icon}</span> '
                    f'<strong style="font-size:.9rem;">{nom}</strong><br>'
                    f'<span style="font-size:.8rem;opacity:.75;">{montant_str}</span><br>'
                    f'<span style="font-size:.75rem;opacity:.55;">{detail}</span>'
                    f"</div>",
                    unsafe_allow_html=True,
                )

        if invest["source"] != "—":
            st.caption(f"Source : {invest['source']} — {mois}")

        st.markdown("")
        # Flags manuels semaines_audit (mise à jour directe)
        with st.expander("Marquer manuellement", expanded=False):
            st.caption("Cochez après avoir effectué le virement. Met à jour semaines_audit.")
            pea_check = st.checkbox("PEA Fortuneo versé", value=invest["pea"], key="inv_pea_manual")
            av_fe_check = st.checkbox(
                "AV Linxea — Fonds euros versé", value=invest["av_fe"], key="inv_av_fe_manual"
            )
            av_uc_check = st.checkbox(
                "AV Linxea — UC diversifiés versé", value=invest["av_uc"], key="inv_av_uc_manual"
            )
            if st.button("Enregistrer", key="inv_save"):
                from src.core.system_engine import get_or_create_week_id

                week_id = get_or_create_week_id(datetime.date.today().isoformat())
                with db_session() as conn:
                    conn.execute(
                        """UPDATE semaines_audit
                           SET investissement_pea=?, av_fonds_euros=?, av_uc_diversifies=?,
                               updated_at=datetime('now')
                           WHERE id=?""",
                        (int(pea_check), int(av_fe_check), int(av_uc_check), week_id),
                    )
                st.success("Enregistré.")
                st.rerun()

    st.markdown("---")

    # ── 2. Sankey mensuel ─────────────────────────────────────────────────────
    st.markdown("#### Flux budgétaire mensuel")
    try:
        import yaml

        from src.collectors.finance_viz import _build_sankey

        if _BUDGET_FILE.exists():
            budget = yaml.safe_load(_BUDGET_FILE.read_text(encoding="utf-8")) or {}
            st.plotly_chart(_build_sankey(budget), use_container_width=True)
            st.caption("Budget théorique — modifier via `data/budget.yaml`")
        else:
            st.info("data/budget.yaml introuvable.")
    except Exception as e:
        st.warning(f"Sankey indisponible : {e}")

    st.markdown("---")

    # ── 3. Sync Powens ────────────────────────────────────────────────────────
    from src.config import get_secret

    has_token = bool(get_secret("powens", "access_token"))

    with st.expander("🔗 Open Banking — Sync Powens", expanded=False):
        if not has_token:
            st.warning("powens.access_token absent de secrets.toml.")
        else:
            col_s, col_b = st.columns([3, 1])
            with col_s:
                try:
                    with db_session() as _c:
                        last = _c.execute(
                            "SELECT last_sync FROM powens_credentials ORDER BY updated_at DESC LIMIT 1"
                        ).fetchone()
                    st.caption(
                        f"Dernière sync : {last['last_sync'] if last and last['last_sync'] else 'jamais'}"
                    )
                except Exception:
                    st.caption("Statut indisponible.")
            with col_b:
                if st.button("🔄 Sync", use_container_width=True):
                    try:
                        from src.collectors.powens_collector import PowensSyncService

                        with st.spinner("Synchronisation…"):
                            summary = PowensSyncService().sync_all()
                        if summary["erreurs"]:
                            st.warning(f"Partielle — {summary['erreurs'][0]}")
                        else:
                            st.success(
                                f"✓ {summary['comptes_syncés']} comptes · {summary['net_worth']:,.2f} €"
                            )
                        st.rerun()
                    except Exception as e:
                        st.error(str(e))
        st.caption("Fallback CSV → `python3 -m src.collectors.finance_collector`")

    st.markdown("---")

    # ── 4. Matelas + Deadlines ────────────────────────────────────────────────
    st.info(
        "**Analyse stratégique (Conseil Alexandre) :**  \n"
        "Matelas de sécurité à doubler à 6 000 €. ETF CAC à capitalisation. "
        "Répartition 50/50 fonds euros / UC diversifiés sur AV Linxea Suravenir 2.",
        icon=None,
    )

    col_m, col_d = st.columns([1.2, 1], gap="large")
    with col_m:
        st.markdown("#### Matelas de sécurité — Objectif 6 000 €")
        try:
            import pandas as pd

            df_mat = pd.DataFrame(_MATELAS)
            total_mat = df_mat["Solde (€)"].sum()
            df_mat.loc[len(df_mat)] = {"Compte": "**TOTAL**", "Solde (€)": total_mat, "Note": ""}
            st.dataframe(df_mat, use_container_width=True, hide_index=True)
        except Exception:
            for r in _MATELAS:
                st.text(f"{r['Compte']:<25} {r['Solde (€)']:>6} €")
        total_mat = sum(r["Solde (€)"] for r in _MATELAS)
        pct = min(total_mat / 6000 * 100, 100)
        st.metric("Progression matelas", f"{total_mat:,.0f} € / 6 000 €", delta=f"{pct:.0f}%")
        st.progress(int(pct))

    with col_d:
        st.markdown("#### Deadlines budgétaires")
        for d in _DEADLINES:
            color = PALETTE["blue_green"] if d["Statut"] == "ACCOMPLI" else PALETTE["amber"]
            st.markdown(
                f'<div style="border-left:3px solid {color};padding:6px 14px;margin-bottom:8px;">'
                f"<strong>{d['Date']}</strong><br>{d['Objectif']}<br>"
                f'<span style="font-size:.8rem;color:{color};">{d["Statut"]}</span>'
                f"</div>",
                unsafe_allow_html=True,
            )


# ─────────────────────────────────────────────────────────────────────────────
# RENDU PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────


def render(current_week: dict | None) -> None:
    st.header("FORGE — Projets & Engagement")

    _init_task_state()

    tab_fin, tab_ns, tab_rsv = st.tabs(["Finance", "Nano-Sentry", "Réserve"])

    with tab_fin:
        _tab_finance()

    with tab_ns:
        _tab_nano_sentry()

    with tab_rsv:
        _tab_reserve()
