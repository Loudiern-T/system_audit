"""
Collecteur de données financières — Phase 3 Finance.

Sources :
  - CMB  : CSV exports + soldes.yaml  → data/inbox/cmb/
  - Fortuneo : CSV export             → data/inbox/fortuneo/   (à venir)
  - Revolut  : CSV export             → data/inbox/revolut/    (à venir)
  - Linxea   : linxea_valuation.yaml  → data/inbox/

Usage :
    python -m core.finance_collector          # résumé complet
    python -m core.finance_collector --month 2026-05
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import NamedTuple

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    import yaml
except ImportError:
    raise SystemExit("pyyaml manquant — pip install pyyaml")

INBOX = ROOT_DIR / "data" / "inbox"
CATEGORIES_FILE = ROOT_DIR / "data" / "categories.yaml"


# ── Types ──────────────────────────────────────────────────────────────────────

class Transaction(NamedTuple):
    date_op: date
    date_val: date
    libelle: str
    debit: float
    credit: float
    categorie: str = "non_categorise"

    @property
    def montant(self) -> float:
        return self.credit - self.debit

    @property
    def est_credit(self) -> bool:
        return self.credit > 0


# ── Catégorisation ─────────────────────────────────────────────────────────────

def _load_categories() -> dict[str, list[str]]:
    if not CATEGORIES_FILE.exists():
        return {}
    with CATEGORIES_FILE.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _categorise(libelle: str, rules: dict[str, list[str]]) -> str:
    lib_up = libelle.upper()
    for categorie, mots in rules.items():
        for mot in mots:
            if mot.upper() in lib_up:
                return categorie
    return "non_categorise"


# ── Parseur CMB ────────────────────────────────────────────────────────────────

def _parse_float_fr(s: str) -> float:
    s = s.strip().strip('"').replace("\xa0", "").replace(" ", "")
    if not s:
        return 0.0
    return float(s.replace(",", "."))


def _parse_date_fr(s: str) -> date:
    s = s.strip().strip('"')
    return datetime.strptime(s, "%d/%m/%Y").date()


def parse_cmb_csv(path: Path, rules: dict) -> list[Transaction]:
    txs: list[Transaction] = []
    with path.open(encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f, delimiter=";", quotechar='"')
        header = next(reader, None)
        if header is None:
            return txs
        for row in reader:
            if len(row) < 5:
                continue
            try:
                d_op = _parse_date_fr(row[0])
                d_val = _parse_date_fr(row[1])
                lib = row[2].strip().strip('"')
                debit = _parse_float_fr(row[3])
                credit = _parse_float_fr(row[4])
            except (ValueError, IndexError):
                continue
            cat = _categorise(lib, rules)
            txs.append(Transaction(d_op, d_val, lib, debit, credit, cat))
    return txs


def load_cmb(month: str | None = None) -> dict:
    """Charge tous les CSV CMB et le fichier soldes.yaml.

    Returns un dict avec :
      - soldes   : dict des soldes par compte
      - txs      : liste de toutes les transactions
      - txs_mois : transactions filtrées sur le mois YYYY-MM
    """
    rules = _load_categories()
    cmb_dir = INBOX / "cmb"

    # Soldes
    soldes_file = cmb_dir / "soldes.yaml"
    soldes: dict = {}
    if soldes_file.exists():
        with soldes_file.open(encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        soldes = raw.get("comptes", {})
        soldes["_date"] = raw.get("date", "?")

    # Transactions
    all_txs: list[Transaction] = []
    for csv_file in sorted(cmb_dir.glob("*.csv")):
        if csv_file.name.startswith("EXEMPLE_"):
            continue
        all_txs.extend(parse_cmb_csv(csv_file, rules))

    # Déduplique (même date + libellé + montant peut apparaître dans plusieurs exports)
    seen: set[tuple] = set()
    unique: list[Transaction] = []
    for tx in all_txs:
        key = (tx.date_op, tx.libelle, tx.debit, tx.credit)
        if key not in seen:
            seen.add(key)
            unique.append(tx)

    unique.sort(key=lambda t: t.date_op, reverse=True)

    # Filtre mensuel
    if month:
        y, m = int(month[:4]), int(month[5:7])
        txs_mois = [t for t in unique if t.date_op.year == y and t.date_op.month == m]
    else:
        today = date.today()
        txs_mois = [t for t in unique if t.date_op.year == today.year and t.date_op.month == today.month]

    return {"soldes": soldes, "txs": unique, "txs_mois": txs_mois}


# ── Affichage ──────────────────────────────────────────────────────────────────

_CATS_FR = {
    "revenus":               "Revenus",
    "fixes":                 "Dépenses fixes",
    "variables":             "Dépenses variables",
    "epargne_investissement":"Épargne / Investissement",
    "virements_internes":    "Virements internes",
    "non_categorise":        "Non catégorisé",
}

_SEP = "─" * 52


def _fmt(amount: float, sign: bool = True) -> str:
    prefix = "+" if sign and amount > 0 else ""
    return f"{prefix}{amount:>10.2f} €"


def display_cmb(data: dict, month: str | None = None) -> None:
    soldes = data["soldes"]
    txs_mois = data["txs_mois"]

    mois_label = month or date.today().strftime("%Y-%m")
    print(f"\n{'═'*52}")
    print(f"  CMB — Soldes au {soldes.get('_date', '?')}")
    print(_SEP)

    total_cmb = 0.0
    for key, acc in soldes.items():
        if key.startswith("_"):
            continue
        s = acc.get("solde", 0.0)
        total_cmb += s
        note = f"  ← {acc['note']}" if acc.get("note") else ""
        print(f"  {acc['nom']:<28} {s:>9.2f} €{note}")

    print(_SEP)
    print(f"  {'Total CMB':<28} {total_cmb:>9.2f} €")
    print(f"{'═'*52}")

    if not txs_mois:
        print(f"\n  (aucune transaction pour {mois_label})")
        return

    print(f"\n  Transactions — {mois_label} ({len(txs_mois)} opérations)")
    print(_SEP)

    # Regroupement par catégorie
    by_cat: dict[str, list[Transaction]] = {}
    for tx in txs_mois:
        by_cat.setdefault(tx.categorie, []).append(tx)

    totaux: dict[str, float] = {}
    for cat_key in ["revenus", "fixes", "variables", "epargne_investissement", "virements_internes", "non_categorise"]:
        txs_cat = by_cat.get(cat_key, [])
        if not txs_cat:
            continue
        total_cat = sum(t.montant for t in txs_cat)
        totaux[cat_key] = total_cat
        label = _CATS_FR.get(cat_key, cat_key)
        print(f"\n  {label} {_fmt(total_cat)}")
        for tx in sorted(txs_cat, key=lambda t: abs(t.montant), reverse=True):
            lib = tx.libelle[:36]
            print(f"    {tx.date_op}  {lib:<36}  {_fmt(tx.montant)}")

    print(f"\n{_SEP}")
    flux_entrant = totaux.get("revenus", 0.0)
    flux_sortant = sum(v for k, v in totaux.items() if k != "revenus")
    print(f"  Revenus totaux          {_fmt(flux_entrant)}")
    print(f"  Sorties totales         {_fmt(flux_sortant)}")
    print(f"  Solde net du mois       {_fmt(flux_entrant + flux_sortant)}")
    print(f"{'═'*52}\n")


def get_summary(month: str | None = None) -> dict:
    """Retourne un dict structuré pour injection Notion / Sankey."""
    cmb = load_cmb(month)
    soldes = cmb["soldes"]

    total_cmb = sum(
        acc.get("solde", 0.0)
        for k, acc in soldes.items()
        if not k.startswith("_")
    )

    txs = cmb["txs_mois"]
    revenus = sum(t.montant for t in txs if t.categorie == "revenus")
    fixes = sum(t.montant for t in txs if t.categorie == "fixes")
    variables = sum(t.montant for t in txs if t.categorie == "variables")
    epargne = sum(t.montant for t in txs if t.categorie == "epargne_investissement")

    return {
        "date": soldes.get("_date"),
        "cmb_total": total_cmb,
        "cmb_cheques": soldes.get("cheques", {}).get("solde", 0.0),
        "cmb_livret_jeune": soldes.get("livret_jeune", {}).get("solde", 0.0),
        "cmb_lep": soldes.get("lep", {}).get("solde", 0.0),
        "revenus_mois": revenus,
        "fixes_mois": fixes,
        "variables_mois": variables,
        "epargne_mois": epargne,
        "solde_net_mois": revenus + fixes + variables + epargne,
        "nb_transactions": len(txs),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Résumé financier CMB depuis les exports CSV.")
    parser.add_argument(
        "--month",
        default=None,
        help="Mois à analyser au format YYYY-MM (défaut : mois en cours)",
    )
    args = parser.parse_args()

    cmb_data = load_cmb(args.month)
    display_cmb(cmb_data, args.month)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
