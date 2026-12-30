"""Маршрути системного адміністрування (/api/v1/admin, роль admin)."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_client_ip, get_locale, normalize_utc_param, require_admin
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.core.exceptions import NotImplementedFeatureError
from Task2.VivariumSync.app.core.i18n import SupportedLocale
from Task2.VivariumSync.app.models.admin import CertificateMeta
from Task2.VivariumSync.app.models.terrarium import ConditionProfile
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.admin import AuditLogRepository, CertificateRepository
from Task2.VivariumSync.app.repositories.terrarium import ConditionProfileRepository
from Task2.VivariumSync.app.repositories.user import UserRepository
from Task2.VivariumSync.app.schemas.admin import (
    AuditLogRead,
    CertificateCreate,
    CertificateRead,
    CertificateStatus,
    CertificateUpdate,
)
from Task2.VivariumSync.app.schemas.common import PaginatedResponse, SortOrder
from Task2.VivariumSync.app.schemas.terrarium import ConditionProfileCreate, ConditionProfileRead
from Task2.VivariumSync.app.schemas.user import UserAdminUpdate, UserRead, UserRole
from Task2.VivariumSync.app.services.admin import AdminService
from Task2.VivariumSync.app.services.terrarium import ConditionProfileService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=PaginatedResponse[UserRead])
def admin_list_users(
    role: UserRole | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: Literal["email", "role", "created_at_utc"] = "created_at_utc",
    order: SortOrder = "desc",
    locale: SupportedLocale = Depends(get_locale),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[UserRead]:
    items, total = UserRepository(db).list_users(
        role=role,
        is_active=is_active,
        limit=limit,
        offset=offset,
        sort_by=sort_by,
        order=order,
    )
    return PaginatedResponse(
        items=[UserRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.patch("/users/{user_id}", response_model=UserRead)
def admin_update_user(
    user_id: uuid.UUID,
    payload: UserAdminUpdate,
    ip_address: str | None = Depends(get_client_ip),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> User:
    return AdminService(db).update_user(user_id, payload, admin, ip_address=ip_address)


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogRead])
def admin_list_audit_logs(
    action: str | None = Query(default=None),
    actor_user_id: uuid.UUID | None = Query(default=None),
    date_from: datetime | None = Query(default=None, alias="from"),
    date_to: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    locale: SupportedLocale = Depends(get_locale),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AuditLogRead]:
    items, total = AuditLogRepository(db).list_logs(
        action=action,
        actor_user_id=actor_user_id,
        date_from=normalize_utc_param(date_from),
        date_to=normalize_utc_param(date_to),
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[AuditLogRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.get("/reference-profiles", response_model=PaginatedResponse[ConditionProfileRead])
def admin_list_reference_profiles(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    locale: SupportedLocale = Depends(get_locale),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ConditionProfileRead]:
    items, total = ConditionProfileRepository(db).list_templates(
        limit=limit,
        offset=offset,
        locale=locale,
    )
    return PaginatedResponse(
        items=[ConditionProfileRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.post(
    "/reference-profiles",
    response_model=ConditionProfileRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_reference_profile(
    payload: ConditionProfileCreate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ConditionProfile:
    return ConditionProfileService(db).create_profile(payload, admin, is_template=True)


# --- Контракти резервного копіювання та експорту/імпорту (реалізація у ЛР №3) ---


@router.post("/backups", status_code=501)
def admin_create_backup(_admin: User = Depends(require_admin)) -> None:
    raise NotImplementedFeatureError("admin_backups")


@router.post("/backups/{backup_id}/restore", status_code=501)
def admin_restore_backup(
    backup_id: str,
    _admin: User = Depends(require_admin),
) -> None:
    raise NotImplementedFeatureError("admin_backup_restore")


@router.get("/export", status_code=501)
def admin_export_data(_admin: User = Depends(require_admin)) -> None:
    raise NotImplementedFeatureError("admin_export")


@router.post("/import", status_code=501)
def admin_import_data(_admin: User = Depends(require_admin)) -> None:
    raise NotImplementedFeatureError("admin_import")


# --- Метадані TLS-сертифікатів ---


@router.get("/certificates", response_model=PaginatedResponse[CertificateRead])
def admin_list_certificates(
    cert_status: CertificateStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    locale: SupportedLocale = Depends(get_locale),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CertificateRead]:
    items, total = CertificateRepository(db).list_all(
        status=cert_status,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[CertificateRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.post(
    "/certificates",
    response_model=CertificateRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_certificate(
    payload: CertificateCreate,
    ip_address: str | None = Depends(get_client_ip),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CertificateMeta:
    return AdminService(db).create_certificate(payload, admin, ip_address=ip_address)


@router.patch("/certificates/{cert_id}", response_model=CertificateRead)
def admin_update_certificate(
    cert_id: uuid.UUID,
    payload: CertificateUpdate,
    ip_address: str | None = Depends(get_client_ip),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CertificateMeta:
    return AdminService(db).update_certificate(cert_id, payload, admin, ip_address=ip_address)