"""Endpoints the customer's chat and the backup form use. See docs/API.md, section 4."""

from fastapi import APIRouter

from app.config import settings

router = APIRouter(prefix="/api", tags=["customer"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "ai_mode": settings.ai_mode}
