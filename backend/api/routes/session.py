"""
Implements Session endpoints: GET /api/v1/session
"""

from fastapi import APIRouter
from state.session_manager import session_manager
from schemas.data_contracts import SessionContext

router = APIRouter()

@router.get("/api/v1/session", response_model=SessionContext)
async def get_session_context():
    return await session_manager.get_context()
