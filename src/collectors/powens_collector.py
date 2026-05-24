"""
PowensSyncService — synchronisation Open Banking via API Powens.

Remplace progressivement l'import CSV pour CMB, Revolut, Linxea, Fortuneo.
Token lu depuis .streamlit/secrets.toml (powens.access_token).
Production : token chiffré dans powens_credentials (Fernet).
"""

from __future__ import annotations

import logging
import sys
from datetime import date, timedelta
from pathlib import Path

import requests

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import get_secret
from src.core.system_engine import get_or_create_week_id
from src.database.connection import db_session

logger = logging.getLogger(__name__)

# ── Config ─────────────────────────────────────────────────────────────────────

BASE_URL = get_secret("powens", "base_url").rstrip("/")

# connector_id Powens → label source dans comptes.source
CONNECTOR_SOURCE: dict[int, str] = {
    13: "Fortuneo",
    14: "CMB",
}

# (connector_id, powens_type) → (type_compte, classe_actif)
# Valeurs classe_actif conformes au CHECK SQLite :
#   'liquidites' | 'livrets' | 'actions' | 'fonds_euros' | 'immobilier'
ACCOUNT_TYPE_MAP: dict[tuple, tuple] = {
    (13, "checking"): ("especes_pea", "liquidites"),
    (13, "market"): ("pea", "actions"),
    (13, "savings"): ("epargne", "livrets"),
    (14, "checking"): ("courant", "liquidites"),
    (14, "savings"): ("livret_jeune", "livrets"),  # affiné par le nom en runtime
    (14, "life_insurance"): ("assurance_vie", "fonds_euros"),
}

# Mots-clés dans le libellé qui classent un virement entrant comme revenu
_REVENUS_KW = {
    "SALAIRE",
    "PAIE",
    "PRIME",
    "APL",
    "CAF",
    "ACTION LOGEMENT",
    "TICKET RESTO",
    "REMBOURSEMENT IMPOTS",
    "TRESOR PUBLIC",
}

# Type Powens → catégorie SQLite par défaut
_TX_TYPE_DEFAULT: dict[str, str] = {
    "transfer": "virements_internes",
    "card": "variables",
    "deferred_card": "variables",
    "order": "epargne_investissement",
    "check": "non_categorise",
    "loan_repayment": "fixes",
    "market_order": "epargne_investissement",
}


class PowensAPIError(Exception):
    pass


# ── Service ────────────────────────────────────────────────────────────────────


class PowensSyncService:
    """Synchronise tous les comptes Powens vers SQLite (comptes, soldes, transactions, positions)."""

    def __init__(self, token: str | None = None):
        self.token = token or get_secret("powens", "access_token")
        if not self.token:
            raise ValueError("Missing secret: powens.access_token")
        self._http = requests.Session()
        self._http.headers.update({"Authorization": f"Bearer {self.token}"})

    # ── HTTP ───────────────────────────────────────────────────────────────────

    def _get(self, endpoint: str, **params) -> dict:
        url = f"{BASE_URL}{endpoint}"
        try:
            r = self._http.get(url, params=params, timeout=15)
        except requests.RequestException as e:
            raise PowensAPIError(f"Réseau {endpoint}: {e}") from e
        if r.status_code == 401:
            raise PowensAPIError("Token expiré ou invalide (401)")
        if r.status_code == 403:
            raise PowensAPIError(f"Accès refusé (403): {endpoint}")
        if r.status_code >= 500:
            raise PowensAPIError(f"Serveur Powens indisponible ({r.status_code}): {endpoint}")
        r.raise_for_status()
        return r.json()

    # ── Mapping ────────────────────────────────────────────────────────────────

    def _map_account(
        self, acc: dict, conn_to_connector: dict | None = None
    ) -> tuple[str, str, str]:
        """(source, type_compte, classe_actif) depuis un compte Powens."""
        connection_id = acc.get("id_connection")
        connector_id = (conn_to_connector or {}).get(connection_id, connection_id)
        powens_type = acc.get("type", "unknown")
        source = CONNECTOR_SOURCE.get(connector_id, f"connector_{connector_id}")
        type_compte, classe_actif = ACCOUNT_TYPE_MAP.get(
            (connector_id, powens_type), ("courant", "liquidites")
        )
        # Affinage CMB savings : Livret Jeune vs LEP via le nom du compte
        if connector_id == 14 and powens_type == "savings":
            name_up = (acc.get("name") or acc.get("original_name") or "").upper()
            if "LEP" in name_up:
                type_compte = "lep"
            elif "JEUNE" in name_up:
                type_compte = "livret_jeune"
        return source, type_compte, classe_actif

    def _map_tx_category(self, tx: dict) -> str:
        """Catégorie SQLite depuis le type Powens + libellé."""
        tx_type = tx.get("type", "")
        value = float(tx.get("value") or 0.0)
        wording = (tx.get("original_wording") or tx.get("wording") or "").upper()

        if tx_type == "transfer" and value > 0:
            if any(kw in wording for kw in _REVENUS_KW):
                return "revenus"
        return _TX_TYPE_DEFAULT.get(tx_type, "non_categorise")

    # ── DB ─────────────────────────────────────────────────────────────────────

    def _upsert_compte(
        self, conn, source: str, type_compte: str, libelle: str, classe_actif: str
    ) -> int:
        row = conn.execute(
            "SELECT id FROM comptes WHERE source=? AND type_compte=?",
            (source, type_compte),
        ).fetchone()
        if row:
            return row["id"]
        return conn.execute(
            "INSERT INTO comptes (source, type_compte, libelle, classe_actif) VALUES (?,?,?,?)",
            (source, type_compte, libelle, classe_actif),
        ).lastrowid

    def _upsert_solde(
        self, conn, compte_id: int, solde: float, date_snap: str, semaine_id: int
    ) -> None:
        conn.execute(
            """INSERT INTO soldes_comptes (compte_id, date_snapshot, solde, semaine_id)
               VALUES (?,?,?,?)
               ON CONFLICT(compte_id, date_snapshot) DO UPDATE SET solde=excluded.solde""",
            (compte_id, date_snap, solde, semaine_id),
        )

    def _insert_tx(self, conn, tx: dict, compte_id: int, source: str) -> bool:
        date_op = (tx.get("date") or tx.get("application_date") or "")[:10]
        libelle = (tx.get("original_wording") or tx.get("wording") or "")[:255]
        montant = float(tx.get("value") or 0.0)
        categorie = self._map_tx_category(tx)
        try:
            conn.execute(
                """INSERT INTO transactions (date_op, libelle, montant, source, compte_id, categorie)
                   VALUES (?,?,?,?,?,?)
                   ON CONFLICT(date_op, libelle, montant, source) DO NOTHING""",
                (date_op, libelle, montant, source, compte_id, categorie),
            )
            return conn.execute("SELECT changes()").fetchone()[0] > 0
        except Exception as e:
            logger.warning("Tx ignorée (%s): %s", source, e)
            return False

    def _upsert_investment(self, conn, inv: dict, compte_id: int, date_snap: str) -> None:
        conn.execute(
            """INSERT INTO positions_investissement
               (date_snapshot, compte_id, categorie, support, nb_parts, cotation, valeur, plus_value, perf_ytd)
               VALUES (?,?,?,?,?,?,?,?,?)
               ON CONFLICT(date_snapshot, compte_id, support) DO UPDATE SET
                 nb_parts=excluded.nb_parts, cotation=excluded.cotation,
                 valeur=excluded.valeur, plus_value=excluded.plus_value""",
            (
                date_snap,
                compte_id,
                inv.get("vdate") or None,
                (inv.get("label") or inv.get("code") or "inconnu")[:100],
                inv.get("quantity"),
                inv.get("unitprice"),
                float(inv.get("valuation") or 0.0),
                inv.get("diff"),
                str(round(inv.get("diff_percent", 0) or 0, 2))
                if inv.get("diff_percent") is not None
                else None,
            ),
        )

    def _log(self, conn, statut: str, message: str, semaine_id: int) -> None:
        conn.execute(
            """INSERT INTO logs_systeme (type_sync, source, semaine_id, statut, message)
               VALUES ('finance', 'powens', ?, ?, ?)""",
            (semaine_id, statut, message),
        )

    # ── Sync principal ─────────────────────────────────────────────────────────

    def _build_connection_map(self) -> dict[int, int]:
        """Retourne {id_connection: id_connector} pour résoudre la source d'un compte."""
        try:
            data = self._get("/users/me/connections")
            return {c["id"]: c["id_connector"] for c in data.get("connections", [])}
        except PowensAPIError:
            return {}

    def sync_all(self) -> dict:
        """Synchronise tous les comptes actifs. Retourne un dict résumé."""
        today = date.today().isoformat()
        semaine_id = get_or_create_week_id(today)
        min_date = (date.today() - timedelta(days=60)).isoformat()

        summary: dict = {
            "comptes_syncés": 0,
            "transactions_ajoutées": 0,
            "positions_syncées": 0,
            "net_worth": 0.0,
            "erreurs": [],
            "date_sync": today,
        }

        # Résolution id_connection → id_connector (nécessaire pour le mapping source)
        conn_to_connector = self._build_connection_map()

        # 1. Récupération des comptes
        try:
            acc_data = self._get("/users/me/accounts")
        except PowensAPIError as e:
            summary["erreurs"].append(str(e))
            with db_session() as conn:
                self._log(conn, "erreur", str(e), semaine_id)
            return summary

        accounts = [
            a
            for a in acc_data.get("accounts", [])
            if not a.get("deleted") and not a.get("disabled")
        ]

        # Mapping powens account id → local compte_id (pour les investments)
        powens_to_local: dict[int, int] = {}

        with db_session() as conn:
            # 2. Comptes + soldes
            for acc in accounts:
                source, type_compte, classe_actif = self._map_account(acc, conn_to_connector)
                libelle = (acc.get("name") or acc.get("original_name") or source)[:100]
                solde = float(acc.get("balance") or 0.0)
                compte_id = self._upsert_compte(conn, source, type_compte, libelle, classe_actif)
                self._upsert_solde(conn, compte_id, solde, today, semaine_id)
                powens_to_local[acc["id"]] = compte_id
                summary["comptes_syncés"] += 1
                logger.info("Compte synqué : %s / %s = %.2f €", source, type_compte, solde)

            # 3. Transactions (60 derniers jours)
            for acc in accounts:
                compte_id = powens_to_local[acc["id"]]
                connector_id = conn_to_connector.get(
                    acc.get("id_connection"), acc.get("id_connection")
                )
                source = CONNECTOR_SOURCE.get(connector_id, f"connector_{connector_id}")
                try:
                    tx_data = self._get(
                        f"/users/me/accounts/{acc['id']}/transactions",
                        min_date=min_date,
                        limit=200,
                    )
                    for tx in tx_data.get("transactions", []):
                        if self._insert_tx(conn, tx, compte_id, source):
                            summary["transactions_ajoutées"] += 1
                except PowensAPIError as e:
                    msg = f"Transactions {source}: {e}"
                    summary["erreurs"].append(msg)
                    logger.warning(msg)

            # 4. Investments (PEA + AV)
            try:
                inv_data = self._get("/users/me/investments")
                for inv in inv_data.get("investments", []):
                    powens_acc_id = inv.get("id_account")
                    compte_id = powens_to_local.get(powens_acc_id)
                    if not compte_id:
                        continue
                    self._upsert_investment(conn, inv, compte_id, today)
                    summary["positions_syncées"] += 1
            except PowensAPIError as e:
                msg = f"Investments: {e}"
                summary["erreurs"].append(msg)
                logger.warning(msg)

            # 5. Net worth total → semaines_audit.capital_eur
            rows = conn.execute(
                """SELECT sc.solde FROM soldes_comptes sc
                   JOIN comptes c ON sc.compte_id=c.id
                   WHERE sc.date_snapshot=? AND c.actif=1""",
                (today,),
            ).fetchall()
            net_worth = sum(r["solde"] for r in rows)
            conn.execute(
                "UPDATE semaines_audit SET capital_eur=?, updated_at=datetime('now') WHERE id=?",
                (net_worth, semaine_id),
            )
            summary["net_worth"] = net_worth

            # 6. Mise à jour last_sync dans powens_credentials
            conn.execute(
                "UPDATE powens_credentials SET last_sync=datetime('now'), updated_at=datetime('now')"
            )

            status = "ok" if not summary["erreurs"] else "partiel"
            self._log(
                conn,
                status,
                f"Sync {status} — {summary['comptes_syncés']} comptes, "
                f"{summary['transactions_ajoutées']} tx, {summary['positions_syncées']} positions",
                semaine_id,
            )

        return summary

    # ── Statut connexion ───────────────────────────────────────────────────────

    def check_status(self) -> dict:
        """Vérifie l'état des connexions Powens. Retourne un dict par institution."""
        try:
            data = self._get("/users/me/connections")
        except PowensAPIError as e:
            return {"error": str(e)}

        result = {}
        for c in data.get("connections", []):
            source = CONNECTOR_SOURCE.get(c["id_connector"], f"connector_{c['id_connector']}")
            result[source] = {
                "conn_id": c["id"],
                "state": c.get("state"),
                "error": c.get("error"),
                "last_update": c.get("last_update"),
                "ok": c.get("state") is None and c.get("error") is None,
            }
        return result
