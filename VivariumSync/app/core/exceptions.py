"""Типізовані винятки застосунку, які перетворюються на єдиний JSON-формат помилок."""

from typing import Any


class AppError(Exception):
    """Базовий виняток прикладної логіки з HTTP-кодом і ключем локалізації."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message_key: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message_key = message_key or code
        self.details = details or {}


class BadRequestError(AppError):
    def __init__(self, message_key: str = "BAD_REQUEST", details: dict[str, Any] | None = None) -> None:
        super().__init__(400, "BAD_REQUEST", message_key, details)


class UnauthorizedError(AppError):
    def __init__(self, message_key: str = "UNAUTHORIZED", details: dict[str, Any] | None = None) -> None:
        super().__init__(401, "UNAUTHORIZED", message_key, details)


class ForbiddenError(AppError):
    def __init__(self, message_key: str = "FORBIDDEN", details: dict[str, Any] | None = None) -> None:
        super().__init__(403, "FORBIDDEN", message_key, details)


class NotFoundError(AppError):
    def __init__(self, resource: str = "resource", details: dict[str, Any] | None = None) -> None:
        payload = {"resource": resource, **(details or {})}
        super().__init__(404, "NOT_FOUND", "NOT_FOUND", payload)


class ConflictError(AppError):
    def __init__(self, message_key: str = "CONFLICT", details: dict[str, Any] | None = None) -> None:
        super().__init__(409, "CONFLICT", message_key, details)


class NotImplementedFeatureError(AppError):
    def __init__(self, feature: str) -> None:
        super().__init__(501, "NOT_IMPLEMENTED", "NOT_IMPLEMENTED", {"feature": feature})