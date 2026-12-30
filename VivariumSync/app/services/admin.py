"""Сервіс адміністративних операцій: користувачі, аудит, сертифікати."""

import uuid

from sqlalchemy.orm import Session

from Task2.VivariumSync.app.core.exceptions import AppError, NotFoundError
from Task2.VivariumSync.app.models.admin import CertificateMeta
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.admin import AuditLogRepository, CertificateRepository
from Task2.VivariumSync.app.repositories.user import RefreshTokenRepository, UserRepository
from Task2.VivariumSync.app.schemas.admin import CertificateCreate, CertificateUpdate
from Task2.VivariumSync.app.schemas.user import UserAdminUpdate


class AdminService:
    """Інкапсулює дії системного адміністратора з обов'язковим журналюванням аудиту."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.tokens = RefreshTokenRepository(db)
        self.audit = AuditLogRepository(db)
        self.certificates = CertificateRepository(db)

    def update_user(
        self,
        target_user_id: uuid.UUID,
        payload: UserAdminUpdate,
        admin: User,
        *,
        ip_address: str | None = None,
    ) -> User:
        target = self.users.get_by_id(target_user_id)
        if target is None:
            raise NotFoundError("user")

        changes = payload.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(target, field, value)

        self.users.save(target, commit=False)
        if changes.get("is_active") is False:
            self.tokens.revoke_all_for_user(target.id, commit=False)

        self.audit.record(
            actor_user_id=admin.id,
            action="admin.user_update",
            entity_type="user",
            entity_id=str(target.id),
            details_json=changes,
            ip_address=ip_address,
            commit=True,
        )
        self.db.refresh(target)
        return target

    def create_certificate(
        self,
        payload: CertificateCreate,
        admin: User,
        *,
        ip_address: str | None = None,
    ) -> CertificateMeta:
        cert = CertificateMeta(
            registered_by_user_id=admin.id,
            **payload.model_dump(),
        )
        self.certificates.save(cert, commit=False)
        self.audit.record(
            actor_user_id=admin.id,
            action="admin.certificate_create",
            entity_type="certificate_meta",
            entity_id=str(cert.id),
            details_json={"subject": cert.subject, "fingerprint": cert.fingerprint_sha256},
            ip_address=ip_address,
            commit=True,
        )
        self.db.refresh(cert)
        return cert

    def update_certificate(
        self,
        cert_id: uuid.UUID,
        payload: CertificateUpdate,
        admin: User,
        *,
        ip_address: str | None = None,
    ) -> CertificateMeta:
        cert = self.certificates.get_by_id(cert_id)
        if cert is None:
            raise NotFoundError("certificate_meta")

        changes = payload.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(cert, field, value)

        if cert.valid_from_utc >= cert.valid_until_utc:
            raise AppError(
                422,
                "VALIDATION_ERROR",
                "VALIDATION_ERROR",
                {"field": "valid_until_utc", "rule": "valid_from_utc < valid_until_utc"},
            )

        self.certificates.save(cert, commit=False)
        self.audit.record(
            actor_user_id=admin.id,
            action="admin.certificate_update",
            entity_type="certificate_meta",
            entity_id=str(cert.id),
            details_json={
                k: v.isoformat() if hasattr(v, "isoformat") else v for k, v in changes.items()
            },
            ip_address=ip_address,
            commit=True,
        )
        self.db.refresh(cert)
        return cert