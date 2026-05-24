"""
Accès unifié aux secrets DynaStasie.

Ordre de résolution :
  1. st.secrets[section][key]   — contexte Streamlit
  2. .streamlit/secrets.toml    — contexte CLI / bot (tomli / tomllib)
  3. os.getenv(key.upper())     — variables d'environnement (Docker, CI)
  4. default                    — valeur par défaut fournie
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

_SECRETS_TOML = Path(__file__).resolve().parents[1] / ".streamlit" / "secrets.toml"

_toml_cache: dict[str, Any] | None = None


def _load_toml() -> dict[str, Any]:
    global _toml_cache
    if _toml_cache is not None:
        return _toml_cache
    if not _SECRETS_TOML.exists():
        _toml_cache = {}
        return _toml_cache
    try:
        import tomllib  # Python 3.11+

        with open(_SECRETS_TOML, "rb") as f:
            _toml_cache = tomllib.load(f)
    except ImportError:
        try:
            import tomli  # backport pour Python < 3.11

            with open(_SECRETS_TOML, "rb") as f:
                _toml_cache = tomli.load(f)
        except ImportError:
            _toml_cache = {}
    return _toml_cache


def get_secret(section: str, key: str, default: str = "") -> str:
    """Retourne le secret identifié par (section, key)."""
    # 1. Contexte Streamlit
    try:
        import streamlit as st

        return str(st.secrets[section][key])
    except Exception:
        pass

    # 2. Lecture directe de secrets.toml (CLI, bots, scripts)
    data = _load_toml()
    value = data.get(section, {}).get(key)
    if value is not None:
        return str(value)

    # 3. Variable d'environnement (Docker, CI)
    env_key = f"{section.upper()}_{key.upper()}"
    value = os.getenv(env_key) or os.getenv(key.upper())
    if value:
        return value

    return default
