"""Перетворення одиниць вимірювання, валідація часових поясів і мовно-залежне сортування."""

from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# коректне сортування незалежно від локалі ОС
_UK_ALPHABET = "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя"
_UK_ORDER = {char: idx for idx, char in enumerate(_UK_ALPHABET)}


def celsius_to_fahrenheit(value: Decimal | float | None) -> float | None:
    """Конвертує температуру з °C у °F з округленням до двох знаків."""
    if value is None:
        return None
    return round(float(value) * 9.0 / 5.0 + 32.0, 2)


def format_temperature(
    value_c: Decimal | float | None,
    unit_system: str = "metric",
) -> tuple[float | None, str]:
    """Повертає пару (значення, позначення одиниці) для metric або imperial."""
    if unit_system == "imperial":
        return celsius_to_fahrenheit(value_c), "F"
    if value_c is None:
        return None, "C"
    return round(float(value_c), 2), "C"


def is_valid_timezone(tz_name: str) -> bool:
    """Перевіряє, чи існує часовий пояс IANA."""
    try:
        ZoneInfo(tz_name)
        return True
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return False


def ensure_utc_iso(dt: datetime | None) -> str | None:
    """Форматує дату й час у рядок ISO 8601 (UTC) із суфіксом Z."""
    if dt is None:
        return None
    utc_dt = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    return utc_dt.isoformat().replace("+00:00", "Z")


def localized_sort_key(text: str | None, locale: str = "uk") -> tuple:
    """Формує ключ сортування рядків із підтримкою української та англійської абеток."""
    normalized = (text or "").strip().lower()
    if locale == "uk":
        return tuple((0, _UK_ORDER[ch]) if ch in _UK_ORDER else (1, ord(ch)) for ch in normalized)
    return tuple((0, ord(ch)) for ch in normalized)