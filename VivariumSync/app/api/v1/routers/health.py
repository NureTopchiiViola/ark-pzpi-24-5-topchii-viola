"""Маршрут перевірки працездатності API та з'єднання з PostgreSQL."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check(response: Response, db: Session = Depends(get_db)) -> HealthResponse:
    """Виконує легкий запит SELECT 1 до СКБД і повертає поточний час сервера в UTC."""
    try:
        db.execute(text("SELECT 1"))
        return HealthResponse(status="ok", database="connected", server_time_utc=utc_now())
    except SQLAlchemyError:
        response.status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
        return HealthResponse(status="degraded", database="error", server_time_utc=utc_now())