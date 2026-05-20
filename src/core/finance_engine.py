from __future__ import annotations

from pathlib import Path

import yaml

from src.database.connection import db_session

ROOT_DIR = Path(__file__).resolve().parents[2]


def get_net_worth() -> list[dict]:
    """Lit le snapshot le plus récent de chaque compte depuis v_net_worth_actuel."""
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM v_net_worth_actuel").fetchall()
    return [dict(r) for r in rows]


def get_net_worth_total() -> float:
    rows = get_net_worth()
    return sum(r["solde"] for r in rows)


def seed_budget_from_yaml(yaml_path: Path | None = None) -> None:
    """
    Importe budget.yaml dans budgets_mensuels / revenus_budget / depenses_budget.
    Idempotent grâce au UNIQUE sur mois_reference.

    Format YAML attendu :
      mois_reference: "2026-05"
      revenus:
        - nom: "Salaire net"
          montant: 1109.64
      depenses:
        logement:
          postes:
            - nom: "Loyer"
              montant: 350.00
    """
    path = yaml_path or ROOT_DIR / "data" / "budget.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))

    mois = data.get("mois_reference") or data.get("mois", "2026-05")
    revenus_list = data.get("revenus", [])
    depenses = data.get("depenses", {})

    total_revenus = sum(
        r["montant"] for r in revenus_list
        if isinstance(r, dict) and isinstance(r.get("montant"), (int, float))
    )

    with db_session() as conn:
        existing = conn.execute(
            "SELECT id FROM budgets_mensuels WHERE mois_reference = ?", (mois,)
        ).fetchone()
        if existing:
            print(f"[budget] Mois {mois} déjà importé — skip.")
            return

        cur = conn.execute(
            "INSERT INTO budgets_mensuels (mois_reference, total_revenus) VALUES (?, ?)",
            (mois, total_revenus),
        )
        budget_id = cur.lastrowid

        for rev in revenus_list:
            if isinstance(rev, dict) and isinstance(rev.get("montant"), (int, float)):
                conn.execute(
                    "INSERT INTO revenus_budget (budget_id, nom, montant) VALUES (?, ?, ?)",
                    (budget_id, rev["nom"], float(rev["montant"])),
                )

        for cat_key, cat_data in depenses.items():
            if not isinstance(cat_data, dict):
                continue
            for poste in cat_data.get("postes", []):
                if isinstance(poste, dict) and isinstance(poste.get("montant"), (int, float)):
                    conn.execute(
                        """INSERT INTO depenses_budget
                           (budget_id, categorie, nom, montant, suivi_mensuel, detail)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (budget_id, cat_key, poste["nom"], float(poste["montant"]),
                         1 if poste.get("suivi_mensuel") else 0,
                         poste.get("detail")),
                    )

    print(f"[budget] {mois} importé — revenus: {total_revenus:.2f}€")


def seed_comptes_from_yaml(yaml_path: Path | None = None) -> None:
    """
    Crée les comptes patrimoniaux depuis budget.yaml (section investissements).
    Ajoute aussi les comptes courants et livrets fixes.
    Idempotent : ne recrée pas un compte existant (même libelle + source).
    """
    path = yaml_path or ROOT_DIR / "data" / "budget.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))

    # Comptes fixes (courant, livrets) — à compléter manuellement si besoin
    comptes_fixes = [
        ("cmb",      "courant",       "CMB Courant",          "liquidites"),
        ("revolut",  "courant",       "Revolut",              "liquidites"),
        ("cmb",      "livret",        "Livret Jeune CMB",     "livrets"),
    ]

    # Comptes investissements depuis budget.yaml → investissements.postes
    depenses = data.get("depenses", {})
    invest_postes = depenses.get("investissements", {}).get("postes", [])

    _CLASSE_MAP = {
        "pea":          "actions",
        "fonds_euros":  "fonds_euros",
        "uc":           "actions",
        "livret":       "livrets",
        "courant":      "liquidites",
    }

    def _guess_classe(nom: str) -> str:
        n = nom.lower()
        if "pea" in n:
            return "actions"
        if "fonds euro" in n or "fonds_euro" in n:
            return "fonds_euros"
        if "uc" in n or "diversif" in n:
            return "actions"
        if "livret" in n:
            return "livrets"
        return "liquidites"

    def _guess_source(nom: str) -> str:
        n = nom.lower()
        if "fortuneo" in n:
            return "fortuneo"
        if "linxea" in n:
            return "linxea"
        return "manuel"

    comptes_invest = [
        (_guess_source(p["nom"]), "investissement", p["nom"], _guess_classe(p["nom"]))
        for p in invest_postes
        if isinstance(p, dict) and p.get("nom")
    ]

    all_comptes = comptes_fixes + comptes_invest

    with db_session() as conn:
        for source, type_compte, libelle, classe_actif in all_comptes:
            existing = conn.execute(
                "SELECT id FROM comptes WHERE libelle = ? AND source = ?", (libelle, source)
            ).fetchone()
            if not existing:
                conn.execute(
                    "INSERT INTO comptes (source, type_compte, libelle, classe_actif) VALUES (?, ?, ?, ?)",
                    (source, type_compte, libelle, classe_actif),
                )
                print(f"[comptes] Ajouté : {libelle} ({classe_actif})")
            else:
                print(f"[comptes] Déjà existant : {libelle} — skip.")
