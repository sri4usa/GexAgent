"""
Implements API routing for all endpoints as specified in the API agent system prompt.
"""

from fastapi import APIRouter
from . import gex, flip, regime, skew, session, macro, opex, journal, analytics, backtest, positions, alerts, providers

router = APIRouter()

router.include_router(gex.router)
router.include_router(flip.router)
router.include_router(regime.router)
router.include_router(skew.router)
router.include_router(session.router)
router.include_router(macro.router)
router.include_router(opex.router)
router.include_router(journal.router)
router.include_router(analytics.router)
router.include_router(backtest.router)
router.include_router(positions.router)
router.include_router(alerts.router)
router.include_router(providers.router)
