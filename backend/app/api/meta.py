from fastapi import APIRouter

from app.config import get_settings
from core.convert import ACCEPTED

router = APIRouter(tags=["meta"])


@router.get("/meta")
def meta():
    """Public facts the UI needs: is the AI configured, and what can be uploaded."""
    s = get_settings()
    return {"ai_enabled": s.ai_enabled, "accepted_extensions": list(ACCEPTED), "max_upload_mb": s.max_upload_mb}
