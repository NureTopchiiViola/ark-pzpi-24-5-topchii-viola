"""Сервіси журналу ручних спостережень та опрацювання сповіщень."""

import uuid

from sqlalchemy.orm import Session

from Task2.VivariumSync.app.core.exceptions import NotFoundError
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.models.observation import Alert, CareObservation
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.observation import AlertRepository, CareObservationRepository
from Task2.VivariumSync.app.schemas.observation import ObservationCreate, ObservationUpdate
from Task2.VivariumSync.app.services.access import get_terrarium_with_access


class ObservationService:
    """CRUD-логіка записів догляду власника."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.observations = CareObservationRepository(db)

    def create(
        self,
        terrarium_id: uuid.UUID,
        payload: ObservationCreate,
        user: User,
    ) -> CareObservation:
        get_terrarium_with_access(self.db, terrarium_id, user)
        obs = CareObservation(
            terrarium_id=terrarium_id,
            author_id=user.id,
            event_type=payload.event_type,
            note_text=payload.note_text,
            image_url=payload.image_url,
            observed_at_utc=payload.observed_at_utc or utc_now(),
        )
        return self.observations.save(obs, commit=True)

    def get_one(
        self,
        terrarium_id: uuid.UUID,
        obs_id: uuid.UUID,
        user: User,
    ) -> CareObservation:
        get_terrarium_with_access(self.db, terrarium_id, user)
        obs = self.observations.get_by_id_and_terrarium(obs_id, terrarium_id)
        if obs is None:
            raise NotFoundError("care_observation")
        return obs

    def update(
        self,
        terrarium_id: uuid.UUID,
        obs_id: uuid.UUID,
        payload: ObservationUpdate,
        user: User,
    ) -> CareObservation:
        obs = self.get_one(terrarium_id, obs_id, user)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(obs, field, value)
        return self.observations.save(obs, commit=True)

    def delete(self, terrarium_id: uuid.UUID, obs_id: uuid.UUID, user: User) -> None:
        obs = self.get_one(terrarium_id, obs_id, user)
        self.observations.delete(obs, commit=True)


class AlertService:
    """Перегляд і закриття активних тривог тераріуму."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.alerts = AlertRepository(db)

    def resolve(self, terrarium_id: uuid.UUID, alert_id: uuid.UUID, user: User) -> Alert:
        get_terrarium_with_access(self.db, terrarium_id, user)
        alert = self.alerts.get_by_id_and_terrarium(alert_id, terrarium_id)
        if alert is None:
            raise NotFoundError("alert")
        return self.alerts.resolve(alert, commit=True)