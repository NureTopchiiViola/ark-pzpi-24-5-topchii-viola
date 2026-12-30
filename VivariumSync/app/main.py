"""Головний модуль FastAPI серверної частини VivariumSync."""

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from Task2.VivariumSync.app.api.v1.router import api_v1_router
from Task2.VivariumSync.app.core.config import get_settings
from Task2.VivariumSync.app.core.exceptions import AppError
from Task2.VivariumSync.app.core.i18n import resolve_locale, translate
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.schemas.common import ErrorResponse


def _error_json(
    *,
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    locale: str = "uk",
) -> JSONResponse:
    """Формує єдину локалізовану JSON-відповідь про помилку."""
    body = ErrorResponse(
        code=code,
        message=message,
        details=details or {},
        timestamp=utc_now(),
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
        headers={"Content-Language": locale},
    )


def create_app() -> FastAPI:
    """Фабрика FastAPI-застосунку (зручно для тестів pytest та Uvicorn)."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        description=(
            "RESTful API серверної частини програмної системи "
            "для моніторингу стану домашніх улюбленців VivariumSync."
        ),
        openapi_url="/openapi.json",
        docs_url="/docs",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        locale = resolve_locale(request.headers.get("accept-language"), settings.default_locale)
        return _error_json(
            status_code=exc.status_code,
            code=exc.code,
            message=translate(exc.message_key, locale),
            details=exc.details,
            locale=locale,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        locale = resolve_locale(request.headers.get("accept-language"), settings.default_locale)
        sanitized_errors = [
            {
                "loc": [str(part) for part in err.get("loc", ())],
                "msg": str(err.get("msg", "")),
                "type": str(err.get("type", "")),
            }
            for err in exc.errors()
        ]
        return _error_json(
            status_code=422,
            code="VALIDATION_ERROR",
            message=translate("VALIDATION_ERROR", locale),
            details={"errors": sanitized_errors},
            locale=locale,
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        locale = resolve_locale(request.headers.get("accept-language"), settings.default_locale)
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return _error_json(
            status_code=exc.status_code,
            code=f"HTTP_{exc.status_code}",
            message=detail,
            locale=locale,
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_db_error(request: Request, _exc: SQLAlchemyError) -> JSONResponse:
        locale = resolve_locale(request.headers.get("accept-language"), settings.default_locale)
        return _error_json(
            status_code=500,
            code="INTERNAL_ERROR",
            message=translate("INTERNAL_ERROR", locale),
            locale=locale,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception) -> JSONResponse:
        locale = resolve_locale(request.headers.get("accept-language"), settings.default_locale)
        return _error_json(
            status_code=500,
            code="INTERNAL_ERROR",
            message=translate("INTERNAL_ERROR", locale),
            locale=locale,
        )

    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()