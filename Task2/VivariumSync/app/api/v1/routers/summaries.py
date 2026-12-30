"""Маршрути історії пояснювальних підсумків відхилень LLM."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_locale
from app.core.database import get_db
from app.core.exceptions import NotImplementedFeatureError
from app.core.i18n import SupportedLocale
from app.models.user import User
from app.repositories.observation import LLMSummaryRepository
from app.schemas.common import PaginatedResponse
from app.schemas.observation import LLMSummaryGenerateRequest, LLMSummaryRead
from app.services.access import get_terrarium_with_access

router = APIRouter(prefix="/terrariums/{terrarium_id}/summaries", tags=["summaries"])


@router.get("", response_model=PaginatedResponse[LLMSummaryRead])
def list_summaries(
    terrarium_id: uuid.UUID,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    locale: SupportedLocale = Depends(get_locale),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LLMSummaryRead]:
    get_terrarium_with_access(db, terrarium_id, current_user)
    items, total = LLMSummaryRepository(db).list_by_terrarium(
        terrarium_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[LLMSummaryRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.post("/generate", status_code=501)
def generate_summary(
    terrarium_id: uuid.UUID,
    _payload: LLMSummaryGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Контракт зарезервовано для інтеграції LLM і резервних шаблонів у ЛР №3."""
    get_terrarium_with_access(db, terrarium_id, current_user)
    raise NotImplementedFeatureError("llm_summary_generation")