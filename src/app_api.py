"""
DynaStasie — API REST (stub Phase 4)

Ce module sera activé en Phase 4 pour exposer les données via FastAPI.
La couche data est déjà isolée dans src/core/ et src/database/ —
l'ajout de FastAPI ne nécessitera aucune modification de la logique métier.

Usage futur :
    uvicorn src.app_api:app --reload

Endpoints prévus :
    GET  /api/weeks          → liste des semaines_audit
    GET  /api/weeks/{id}     → détail d'une semaine (hub complet)
    GET  /api/focus/active   → session active ou null
    POST /api/focus/start    → démarrer une session
    POST /api/focus/stop     → arrêter la session active
    POST /api/habits         → upsert habitude du jour
    GET  /api/finance/net-worth → snapshot net worth actuel
"""
from __future__ import annotations

# Phase 4 : décommenter et implémenter
# from fastapi import FastAPI
# from src.core.focus_manager import get_active_session, start_focus_session, stop_focus_session
# from src.core.finance_engine import get_net_worth_total
# from src.database.connection import db_session
#
# app = FastAPI(title="DynaStasie API", version="0.1.0")
#
# @app.get("/api/health")
# def health():
#     return {"status": "ok"}
