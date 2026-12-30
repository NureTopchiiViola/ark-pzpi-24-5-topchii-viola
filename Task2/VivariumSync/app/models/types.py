from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.types import TypeDecorator

# BIGINT у PostgreSQL, INTEGER у SQLite (потрібно для автоінкременту PK у SQLite)
BigIntPK = BigInteger().with_variant(Integer(), "sqlite")

# JSONB у PostgreSQL, JSON у SQLite
PortableJSON = JSON().with_variant(JSONB(), "postgresql")

# INET у PostgreSQL, VARCHAR(45) у SQLite (вміщує IPv4 і IPv6)
PortableINET = String(45).with_variant(INET(), "postgresql")


class UTCDateTime(TypeDecorator):
    """Зберігає час у UTC і гарантує наявність tzinfo=UTC після читання (включно з SQLite)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)