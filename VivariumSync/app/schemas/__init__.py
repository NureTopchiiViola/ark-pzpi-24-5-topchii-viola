"""Точка експорту основних Pydantic-схем."""

from app.schemas.common import ErrorResponse, HealthResponse, PaginatedResponse

__all__ = ["ErrorResponse", "HealthResponse", "PaginatedResponse"]