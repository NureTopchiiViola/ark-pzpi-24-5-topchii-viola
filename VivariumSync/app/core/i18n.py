"""Словники локалізації (українська й англійська) та визначення мови запиту."""

from typing import Literal

SupportedLocale = Literal["uk", "en"]
SUPPORTED_LOCALES: tuple[str, ...] = ("uk", "en")

MESSAGES: dict[str, dict[str, str]] = {
    "uk": {
        "VALIDATION_ERROR": "Помилка валідації вхідних даних.",
        "UNAUTHORIZED": "Потрібна автентифікація або надано недійсні облікові дані.",
        "INVALID_CREDENTIALS": "Невірна адреса електронної пошти або пароль.",
        "INVALID_DEVICE_KEY": "Недійсний або відкликаний ключ доступу пристрою.",
        "INVALID_REFRESH_TOKEN": "Токен оновлення недійсний, прострочений або відкликаний.",
        "USER_INACTIVE": "Обліковий запис деактивовано.",
        "FORBIDDEN": "Недостатньо прав для доступу до цього ресурсу.",
        "NOT_FOUND": "Запитуваний ресурс не знайдено.",
        "CONFLICT": "Конфлікт цілісності або дублювання унікальних даних.",
        "EMAIL_EXISTS": "Користувач із такою адресою електронної пошти вже існує.",
        "BAD_REQUEST": "Некоректний запит для поточної операції.",
        "VENTILATION_MODE_FORBIDDEN": "Обраний режим вентиляції не дозволено профілем умов.",
        "TEMPLATE_ADMIN_ONLY": "Змінювати або видаляти системні шаблони може лише адміністратор.",
        "NOT_IMPLEMENTED": "Ця операція запланована для реалізації в наступному етапі (ЛР №3).",
        "RATE_LIMITED": "Перевищено допустиму частоту запитів.",
        "INTERNAL_ERROR": "Внутрішня помилка сервера.",
        "MANUAL_STOP_NOTE": "Негайна ручна зупинка виконавчих механізмів.",
    },
    "en": {
        "VALIDATION_ERROR": "Input data validation failed.",
        "UNAUTHORIZED": "Authentication is required or credentials are invalid.",
        "INVALID_CREDENTIALS": "Invalid email address or password.",
        "INVALID_DEVICE_KEY": "Invalid or revoked device API key.",
        "INVALID_REFRESH_TOKEN": "Refresh token is invalid, expired, or revoked.",
        "USER_INACTIVE": "User account is deactivated.",
        "FORBIDDEN": "You do not have permission to access this resource.",
        "NOT_FOUND": "The requested resource was not found.",
        "CONFLICT": "Integrity conflict or duplicate unique value.",
        "EMAIL_EXISTS": "A user with this email address already exists.",
        "BAD_REQUEST": "The request is invalid for this operation.",
        "VENTILATION_MODE_FORBIDDEN": "Selected ventilation mode is not allowed by the condition profile.",
        "TEMPLATE_ADMIN_ONLY": "Only an administrator can modify or delete system templates.",
        "NOT_IMPLEMENTED": "This operation is scheduled for the next stage (Lab 3).",
        "RATE_LIMITED": "Request rate limit exceeded.",
        "INTERNAL_ERROR": "Internal server error.",
        "MANUAL_STOP_NOTE": "Immediate manual stop of actuators.",
    },
}


def resolve_locale(accept_language: str | None, fallback: str = "uk") -> SupportedLocale:
    if accept_language:
        for part in accept_language.split(","):
            lang_tag = part.split(";", 1)[0].strip().lower()
            primary = lang_tag.split("-", 1)[0]
            if primary in SUPPORTED_LOCALES:
                return primary  # type: ignore[return-value]
    return "en" if fallback == "en" else "uk"


def translate(key: str, locale: str = "uk") -> str:
    lang = locale if locale in SUPPORTED_LOCALES else "uk"
    return MESSAGES[lang].get(key, MESSAGES["uk"].get(key, key))