from __future__ import annotations

from pathlib import Path

import streamlit as st
import yaml

from src.database.connection import db_session
from src.core.finance_engine import get_net_worth, get_net_worth_total

ROOT_DIR = Path(__file__).resolve().parents[3]
_BUDGET_PATH = ROOT_DIR / "data" / "budget.yaml"


def _load_budget() -> dict:
    if not _BUDGET_PATH.exists():
        return {}
    return yaml.safe_load(_BUDGET_PATH.read_text(encoding="utf-8")) or {}


def _render_sankey(budget: dict) -> None:
    """Affiche le Sankey budgétaire directement dans Streamlit via finance_viz."""
    try:
        from src.collectors.finance_viz import _build_sankey
        fig = _build_sankey(budget)
        st.plotly_chart(fig, use_container_width=True)
    except Exception as exc:
        st.warning(f"Sankey indisponible : {exc}")


def _render_budget_table(budget: dict) -> None:
    revenus   = budget.get("revenus", [])
    depenses  = budget.get("depenses", {})
    mois      = budget.get("mois_reference", "")

    total_rev = sum(r.get("montant", 0) for r in revenus if isinstance(r, dict))
    if total_rev == 0:
        return

    st.markdown(f"**Budget mensuel — {mois}**")

    rows = []
    total_dep = 0.0
    for cat_key, cat_data in depenses.items():
        if not isinstance(cat_data, dict):
            continue
        label   = f"{cat_data.get('emoji', '')} {cat_data.get('label', cat_key)}"
        montant = sum(p.get("montant", 0) for p in cat_data.get("postes", []) if isinstance(p, dict))
        pct     = montant / total_rev * 100 if total_rev else 0
        rows.append({"Catégorie": label, "Montant (€)": f"{montant:.2f}", "% revenus": f"{pct:.1f}%"})
        total_dep += montant

    rows.append({
        "Catégorie": "**Total dépenses**",
        "Montant (€)": f"**{total_dep:.2f}**",
        "% revenus": f"**{total_dep / total_rev * 100:.1f}%**",
    })
    rows.append({
        "Catégorie": "**Revenus totaux**",
        "Montant (€)": f"**{total_rev:.2f}**",
        "% revenus": "**100%**",
    })

    try:
        import pandas as pd
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    except Exception:
        for r in rows:
            st.text(f"{r['Catégorie']:<35} {r['Montant (€)']:>10}  {r['% revenus']:>8}")


def render() -> None:
    st.header("Finance — Patrimoine & Flux")

    # ── Net Worth ─────────────────────────────────────────────────────────────
    rows = get_net_worth()

    if rows:
        total = get_net_worth_total()
        st.metric("Net Worth Total", f"{total:,.2f} €")

        try:
            import pandas as pd
            import plotly.express as px
            df = pd.DataFrame(rows)
            col1, col2 = st.columns(2)
            with col1:
                st.dataframe(df[["libelle", "classe_actif", "solde", "date_snapshot"]],
                             use_container_width=True, hide_index=True)
            with col2:
                fig = px.pie(df, names="classe_actif", values="solde",
                             title="Répartition patrimoniale")
                st.plotly_chart(fig, use_container_width=True)
        except Exception:
            for r in rows:
                st.text(f"{r['libelle']} ({r['classe_actif']}) : {r['solde']:.2f} € — {r['date_snapshot']}")
    else:
        st.info("Aucun snapshot de solde en base. Importez vos fichiers CSV dans `data/inbox/`.")

    st.markdown("---")

    # ── Sankey budgétaire ─────────────────────────────────────────────────────
    budget = _load_budget()
    if budget:
        st.markdown("### Flux budgétaire mensuel")
        _render_sankey(budget)
        st.markdown("---")
        _render_budget_table(budget)
    else:
        st.info("Fichier `data/budget.yaml` introuvable.")

    st.markdown("---")

    # ── Transactions récentes ─────────────────────────────────────────────────
    st.markdown("### Transactions récentes")
    with db_session() as conn:
        txs = conn.execute(
            """SELECT date_op, libelle, montant, source, categorie
               FROM transactions ORDER BY date_op DESC LIMIT 50"""
        ).fetchall()

    if txs:
        try:
            import pandas as pd
            df_tx = pd.DataFrame([dict(r) for r in txs])
            st.dataframe(df_tx, use_container_width=True, hide_index=True)
        except Exception:
            for tx in txs:
                st.text(f"{tx['date_op']}  {tx['montant']:+.2f}€  {tx['libelle']}")
    else:
        st.info("Aucune transaction importée.")
