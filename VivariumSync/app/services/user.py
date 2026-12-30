"""Сервіс керування власним профілем користувача та реалізації прав GDPR."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.models.observation import CareObservation
from Task2.VivariumSync.app.models.terrarium import ConditionProfile, Terrarium
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.admin import AuditLogRepository
from Task2.VivariumSync.app.repositories.user import UserRepository
from Task2.VivariumSync.app.schemas.observation import ObservationRead
from Task2.VivariumSync.app.schemas.terrarium import ConditionProfileRead, TerrariumRead
from Task2.VivariumSync.app.schemas.user import UserExportResponse, UserRead, UserUpdate


class UserService:
    """Операції над власним обліковим записом (профіль, експорт і видалення GDPR)."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.audit = AuditLogRepository(db)

    def update_me(self, user: User, payload: UserUpdate) -> User:
        changes = payload.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(user, field, value)
        return self.users.save(user, commit=True)

    def export_my_data(self, user: User) -> UserExportResponse:
        terrariums = list(
            self.db.scalars(select(Terrarium).where(Terrarium.owner_id == user.id)).all()
        )
        profiles = list(
            self.db.scalars(
                select(ConditionProfile).where(ConditionProfile.created_by_user_id == user.id)
            ).all()
        )
        observations = list(
            self.db.scalars(
                select(CareObservation).where(CareObservation.author_id == user.id)
            ).all()
        )
        return UserExportResponse(
            exported_at_utc=utc_now(),
            user=UserRead.model_validate(user),
            terrariums=[TerrariumRead.model_validate(t).model_dump(mode="json") for t in terrariums],
            condition_profiles=[
                ConditionProfileRead.model_validate(p).model_dump(mode="json") for p in profiles
            ],
            observations=[
                ObservationRead.model_validate(o).model_dump(mode="json") for o in observations
            ],
        )

    def delete_me(self, user: User, *, ip_address: str | None = None) -> None:
        # Фіксуємо знеособлений аудит-запис до каскадного видалення (actor стане NULL)
        self.audit.record(
            actor_user_id=None,
            action="user.gdpr_delete",
            entity_type="user",
            entity_id=str(user.id),
            details_json={"reason": "user_request"},
            ip_address=ip_address,
            commit=False,
        )
        self.users.delete(user, commit=True)