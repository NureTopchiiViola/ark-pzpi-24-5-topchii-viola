"""Базовий репозиторій із безпечним керуванням транзакціями та обробкою помилок БД."""

from typing import Any, Generic, TypeVar

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.exceptions import ConflictError

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """Інкапсулює типові операції CRUD, транзакційний commit/rollback та підрахунок."""

    def __init__(self, db: Session, model: type[ModelT]) -> None:
        self.db = db
        self.model = model

    def get_by_id(self, item_id: Any) -> ModelT | None:
        """Повертає екземпляр моделі за первинним ключем або None."""
        return self.db.get(self.model, item_id)

    def _safe_flush(self, conflict_key: str = "CONFLICT") -> None:
        """Фіксує зміни в поточній транзакції з перетворенням IntegrityError у ConflictError."""
        try:
            self.db.flush()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(conflict_key) from exc
        except SQLAlchemyError:
            self.db.rollback()
            raise

    def _safe_commit(self, conflict_key: str = "CONFLICT") -> None:
        """Завершує транзакцію з гарантованим відкатом у разі збою СКБД."""
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(conflict_key) from exc
        except SQLAlchemyError:
            self.db.rollback()
            raise

    def save(
        self,
        instance: ModelT,
        *,
        commit: bool = True,
        conflict_key: str = "CONFLICT",
    ) -> ModelT:
        """Зберігає новий або змінений запис і повертає його актуальний стан."""
        self.db.add(instance)
        if commit:
            self._safe_commit(conflict_key)
            self.db.refresh(instance)
        else:
            self._safe_flush(conflict_key)
        return instance

    def delete(self, instance: ModelT, *, commit: bool = True) -> None:
        """Видаляє переданий запис із БД."""
        self.db.delete(instance)
        if commit:
            self._safe_commit()
        else:
            self._safe_flush()

    def count_query(self, stmt) -> int:
        """Обчислює загальну кількість рядків, що відповідають підготовленому запиту."""
        count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
        return int(self.db.scalar(count_stmt) or 0)