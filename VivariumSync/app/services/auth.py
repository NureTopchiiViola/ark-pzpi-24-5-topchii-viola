"""Сервіс реєстрації, автентифікації та керування сесіями (JWT + refresh-токени)."""

import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from Task2.VivariumSync.app.core.config import get_settings
from Task2.VivariumSync.app.core.exceptions import ConflictError, UnauthorizedError
from Task2.VivariumSync.app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    utc_now,
    verify_password,
)
from Task2.VivariumSync.app.models.user import RefreshToken, User
from Task2.VivariumSync.app.repositories.admin import AuditLogRepository
from Task2.VivariumSync.app.repositories.user import RefreshTokenRepository, UserRepository
from Task2.VivariumSync.app.schemas.auth import LoginRequest, RegisterRequest, TokenPairResponse


class AuthService:
    """Інкапсулює життєвий цикл облікового входу та ротацію токенів."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.settings = get_settings()
        self.users = UserRepository(db)
        self.tokens = RefreshTokenRepository(db)
        self.audit = AuditLogRepository(db)

    def _issue_token_pair(self, user: User, *, commit: bool = True) -> TokenPairResponse:
        access_token = create_access_token(str(user.id), user.role)
        raw_refresh, refresh_hash = generate_refresh_token()
        expires_at = utc_now() + timedelta(days=self.settings.refresh_token_expire_days)

        token_record = RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at_utc=expires_at,
        )
        self.tokens.save(token_record, commit=commit)

        return TokenPairResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            token_type="bearer",
            expires_in=self.settings.access_token_expire_minutes * 60,
        )

    def register(
        self,
        payload: RegisterRequest,
        *,
        ip_address: str | None = None,
    ) -> User:
        if self.users.get_by_email(payload.email) is not None:
            raise ConflictError("EMAIL_EXISTS", {"field": "email"})

        user = User(
            email=payload.email,
            password_hash=hash_password(payload.password),
            role="owner",
            locale=payload.locale,
            timezone=payload.timezone,
            unit_system=payload.unit_system,
            is_active=True,
        )
        self.users.save(user, commit=False, conflict_key="EMAIL_EXISTS")
        self.audit.record(
            actor_user_id=user.id,
            action="auth.register",
            entity_type="user",
            entity_id=str(user.id),
            details_json={"email": user.email},
            ip_address=ip_address,
            commit=True,
        )
        self.db.refresh(user)
        return user

    def login(
        self,
        payload: LoginRequest,
        *,
        ip_address: str | None = None,
    ) -> TokenPairResponse:
        user = self.users.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("INVALID_CREDENTIALS")
        if not user.is_active:
            raise UnauthorizedError("USER_INACTIVE")

        pair = self._issue_token_pair(user, commit=False)
        self.audit.record(
            actor_user_id=user.id,
            action="auth.login",
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip_address,
            commit=True,
        )
        return pair

    def refresh(self, raw_refresh_token: str) -> TokenPairResponse:
        token_record = self.tokens.get_by_hash(hash_token(raw_refresh_token))
        now = utc_now()
        if (
            token_record is None
            or token_record.revoked_at_utc is not None
            or token_record.expires_at_utc <= now
        ):
            raise UnauthorizedError("INVALID_REFRESH_TOKEN")

        user = self.users.get_by_id(token_record.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("USER_INACTIVE")

        # Ротація: попередній токен одразу відкликається перед видачею нового
        token_record.revoked_at_utc = now
        self.tokens.save(token_record, commit=False)
        return self._issue_token_pair(user, commit=True)

    def logout(self, user: User, raw_refresh_token: str | None = None) -> None:
        now = utc_now()
        if raw_refresh_token:
            token_record = self.tokens.get_by_hash(hash_token(raw_refresh_token))
            if (
                token_record is not None
                and token_record.user_id == user.id
                and token_record.revoked_at_utc is None
            ):
                token_record.revoked_at_utc = now
                self.tokens.save(token_record, commit=True)
            return
        self.tokens.revoke_all_for_user(user.id, revoked_at=now, commit=True)