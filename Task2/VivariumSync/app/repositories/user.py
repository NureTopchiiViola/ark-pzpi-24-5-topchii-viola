"""Репозиторії облікових записів користувачів і токенів оновлення сесій."""

import uuid
from datetime import datetime

from sqlalchemy import asc, desc, select, update
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models.user import RefreshToken, User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """Операції читання, створення, фільтрації й видалення користувачів."""

    _SORT_COLUMNS = {
        "email": User.email,
        "role": User.role,
        "created_at_utc": User.created_at_utc,
    }

    def __init__(self, db: Session) -> None:
        super().__init__(db, User)

    def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email.strip().lower())
        return self.db.scalar(stmt)

    def list_users(
        self,
        *,
        role: str | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
        sort_by: str = "created_at_utc",
        order: str = "desc",
    ) -> tuple[list[User], int]:
        stmt = select(User)
        if role is not None:
            stmt = stmt.where(User.role == role)
        if is_active is not None:
            stmt = stmt.where(User.is_active == is_active)

        total = self.count_query(stmt)
        sort_col = self._SORT_COLUMNS.get(sort_by, User.created_at_utc)
        stmt = stmt.order_by(asc(sort_col) if order == "asc" else desc(sort_col))
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    """Управління хешами refresh-токенів для ротації та відкликання сесій."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, RefreshToken)

    def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return self.db.scalar(stmt)

    def revoke_all_for_user(
        self,
        user_id: uuid.UUID,
        *,
        revoked_at: datetime | None = None,
        commit: bool = True,
    ) -> int:
        timestamp = revoked_at or utc_now()
        stmt = (
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at_utc.is_(None),
            )
            .values(revoked_at_utc=timestamp)
        )
        result = self.db.execute(stmt)
        if commit:
            self._safe_commit()
        else:
            self._safe_flush()
        return int(result.rowcount or 0)