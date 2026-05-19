"""
Test du sandbox Arkéa PSD2 (AIS 1.4.2) — CMB et Fortuneo.

Exécute le flow OAuth2 complet en sandbox (pas de certificat eIDAS requis)
et affiche les comptes + soldes + 5 dernières transactions.

Usage :
    python scripts/arkea_setup.py --bank cmb --psu 123456700
    python scripts/arkea_setup.py --bank fortuneo --psu 123456701

Personas de test disponibles :
    123456700  Francis BERGOT  — 1 compte personnel (CMB/Fortuneo)
    123456701  John ROLLAND    — 2 comptes personnels (CMB/Fortuneo)
    123456710  SOCI BLANC      — 1 compte pro + bénéficiaire (CMB seulement)
    123456703  Pierre BEAU     — aucun compte
    123456704  Samia DAUGAREIL — solde négatif

Prérequis dans .env :
    ARKEA_CLIENT_ID=<votre_client_id_depuis_le_portail>
    ARKEA_REDIRECT_URI=http://localhost:8090/callback
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    import requests
except ImportError:
    raise SystemExit("requests manquant — pip install requests")

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path=None):
        path = Path(dotenv_path) if dotenv_path else Path(".env")
        if not path.exists():
            return False
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
        return True

load_dotenv(ROOT_DIR / ".env")

BANKS = {
    "cmb":     "https://api-sandbox.cmb.fr",
    "fortuneo": "https://api-sandbox.fortuneo.com",
    "cmso":    "https://api-sandbox.cmso.com",
}

AUTHORIZE_URL = "https://api-public.arkea.com/psd2-psu-sandbox/authorize"
DUMMY_SIGNATURE = "xxxxx"


def _headers(access_token: str, request_id: str | None = None) -> dict:
    return {
        "Accept": "application/hal+json; charset=utf-8",
        "Authorization": f"Bearer {access_token}",
        "Signature": DUMMY_SIGNATURE,
        "X-Request-ID": request_id or str(uuid.uuid4()),
    }


def step1_get_auth_code(client_id: str, redirect_uri: str, psu: str) -> str:
    """Simule la redirection PSU et extrait le code d'autorisation."""
    print(f"\n[1/3] Récupération du code d'autorisation (PSU={psu})…")
    state = str(uuid.uuid4())[:8]
    resp = requests.get(
        AUTHORIZE_URL,
        params={
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": "aisp",
            "state": state,
            "psu": psu,
        },
        allow_redirects=False,
        timeout=15,
    )
    location = resp.headers.get("Location", "")
    if resp.status_code != 302 or not location:
        raise SystemExit(
            f"Étape 1 échouée (HTTP {resp.status_code}).\n"
            f"Vérifiez votre ARKEA_CLIENT_ID et ARKEA_REDIRECT_URI.\n"
            f"Réponse : {resp.text[:300]}"
        )
    parsed = urlparse(location)
    params = parse_qs(parsed.query)
    if "error" in params:
        raise SystemExit(f"Étape 1 — accès refusé : {params}")
    code = params.get("code", [None])[0]
    if not code:
        raise SystemExit(f"Code introuvable dans la redirection : {location}")
    print(f"    Code obtenu : {code[:12]}…")
    return code


def step2_get_tokens(base_url: str, client_id: str, redirect_uri: str, code: str) -> dict:
    """Échange le code contre access_token + refresh_token."""
    print("\n[2/3] Échange du code contre un access_token…")
    resp = requests.post(
        f"{base_url}/oauth-authorizationcode-psd2/token",
        data={
            "client_id": client_id,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
            "code": code,
        },
        timeout=15,
    )
    if resp.status_code != 200:
        raise SystemExit(
            f"Étape 2 échouée (HTTP {resp.status_code}) : {resp.text[:400]}"
        )
    tokens = resp.json()
    print(f"    access_token  : {tokens['access_token'][:16]}…")
    print(f"    refresh_token : {tokens['refresh_token'][:16]}…")
    print(f"    expires_in    : {tokens['expires_in']}s")
    return tokens


def refresh_token(base_url: str, refresh_tok: str) -> dict:
    resp = requests.post(
        f"{base_url}/oauth-authorizationcode-psd2/token",
        data={"grant_type": "refresh_token", "refresh_token": refresh_tok},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def step3_fetch_data(base_url: str, access_token: str) -> None:
    """Récupère comptes, soldes et transactions."""
    print("\n[3/3] Lecture des données bancaires…")
    h = _headers(access_token)

    # Comptes
    r = requests.get(f"{base_url}/psd2/v1/accounts", headers=h, timeout=15)
    if r.status_code != 200:
        raise SystemExit(f"GET /accounts échoué ({r.status_code}) : {r.text[:300]}")
    accounts = r.json().get("accounts", [])
    print(f"\n    {len(accounts)} compte(s) trouvé(s) :")

    for acc in accounts:
        acc_id = acc.get("resourceId") or acc.get("accountId", "?")
        iban = acc.get("iban", "—")
        currency = acc.get("currency", "")
        name = acc.get("name") or acc.get("product", "Compte")
        print(f"\n    ┌─ {name} — {iban} ({currency})")

        # Soldes
        r_bal = requests.get(
            f"{base_url}/psd2/v1/accounts/{acc_id}/balances",
            headers=_headers(access_token),
            timeout=15,
        )
        if r_bal.status_code == 200:
            for bal in r_bal.json().get("balances", []):
                btype = bal.get("balanceType", "")
                amount = bal.get("balanceAmount", {})
                print(f"    │  Solde [{btype}] : {amount.get('amount')} {amount.get('currency')}")
        else:
            print(f"    │  Soldes : erreur {r_bal.status_code}")

        # Transactions (5 dernières)
        r_tx = requests.get(
            f"{base_url}/psd2/v1/accounts/{acc_id}/transactions",
            headers=_headers(access_token),
            timeout=15,
        )
        if r_tx.status_code == 200:
            txs = r_tx.json()
            booked = txs.get("transactions", {}).get("booked", [])
            print(f"    │  {len(booked)} transaction(s) — 5 dernières :")
            for tx in booked[:5]:
                date = tx.get("bookingDate", "?")
                amt = tx.get("transactionAmount", {})
                label = tx.get("remittanceInformationUnstructured") or tx.get("creditorName", "—")
                print(f"    │    {date}  {amt.get('amount'):>10} {amt.get('currency')}  {label[:50]}")
        else:
            print(f"    │  Transactions : erreur {r_tx.status_code}")
        print("    └─")

    print("\nSandbox OK — les endpoints répondent correctement.")
    print("Prochaine étape : créer un compte de PRODUCTION sur le portail Arkéa")
    print("et ajouter ARKEA_CLIENT_ID (prod) + certificat eIDAS dans .env.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Test sandbox PSD2 Arkéa — CMB et Fortuneo."
    )
    parser.add_argument(
        "--bank",
        choices=list(BANKS.keys()),
        default="cmb",
        help="Banque cible (cmb | fortuneo | cmso). Défaut : cmb",
    )
    parser.add_argument(
        "--psu",
        default="123456700",
        help="Code d'accès de la persona de test. Défaut : 123456700 (Francis BERGOT)",
    )
    args = parser.parse_args()

    client_id = os.getenv("ARKEA_CLIENT_ID")
    redirect_uri = os.getenv("ARKEA_REDIRECT_URI", "http://localhost:8090/callback")

    if not client_id:
        print(
            "ARKEA_CLIENT_ID manquant dans .env\n\n"
            "Pour l'obtenir :\n"
            "  1. Connecte-toi sur developer.arkea.com\n"
            "  2. Crée une application (\"New Application\")\n"
            "  3. Scope : aisp\n"
            "  4. Redirect URI : http://localhost:8090/callback\n"
            "  5. Copie le Client ID dans .env : ARKEA_CLIENT_ID=xxx\n"
        )
        return 1

    base_url = BANKS[args.bank]
    print(f"Banque : {args.bank.upper()} ({base_url})")
    print(f"Persona : {args.psu}")

    code = step1_get_auth_code(client_id, redirect_uri, args.psu)
    tokens = step2_get_tokens(base_url, client_id, redirect_uri, code)
    step3_fetch_data(base_url, tokens["access_token"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
