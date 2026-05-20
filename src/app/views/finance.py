from __future__ import annotations

import streamlit as st

from src.database.connection import db_session
from src.core.finance_engine import get_net_worth, get_net_worth_total


def render() -> None:
    st.header("Finance — Patrimoine & Flux")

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
                             use_container_width=True)
            with col2:
                fig = px.pie(df, names="classe_actif", values="solde",
                             title="Répartition patrimoniale")
                st.plotly_chart(fig, use_container_width=True)
        except ImportError:
            st.table(rows)
    else:
        st.info("Aucun snapshot de solde en base. Importez vos fichiers CSV dans `data/inbox/`.")

    st.markdown("---")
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
            st.dataframe(df_tx, use_container_width=True)
        except ImportError:
            for tx in txs:
                st.write(dict(tx))
    else:
        st.info("Aucune transaction importée.")
