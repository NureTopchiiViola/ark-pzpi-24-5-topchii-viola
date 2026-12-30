"""Спільні фікстури pytest: ізольована БД SQLite, TestClient і допоміжні хелпери."""

from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import Task2.VivariumSync.app.models  # noqa: F401
from Task2.VivariumSync.app.core.database import Base, get_db
from Task2.VivariumSync.app.core.security import hash_password
from Task2.VivariumSync.app.main import create_app
from Task2.VivariumSync.app.models.user import User


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


@pytest.fixture()
def session_factory() -> Generator[sessionmaker[Session], None, None]:
    """Створює чисту in-memory SQLite БД на кожен тест із підтримкою FK-каскадів."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)
    try:
        yield factory
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(session_factory: sessionmaker[Session]) -> Generator[TestClient, None, None]:
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_login(
    client: TestClient,
    *,
    email: str = "owner@example.com",
    password: str = "SecurePass123!",
    locale: str = "uk",
    unit_system: str = "metric",
) -> dict[str, Any]:
    """Реєструє власника та повертає словник із даними користувача й заголовками JWT."""
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "locale": locale,
            "timezone": "Europe/Kyiv",
            "unit_system": unit_system,
        },
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    tokens = login.json()
    return {
        "user": reg.json(),
        "tokens": tokens,
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
    }


def create_admin_and_login(
    client: TestClient,
    db_session: Session,
    *,
    email: str = "admin@example.com",
    password: str = "AdminSecure123!",
) -> dict[str, Any]:
    """Створює адміністратора напряму в БД і виконує вхід через API."""
    admin = User(
        email=email,
        password_hash=hash_password(password),
        role="admin",
        locale="uk",
        timezone="Europe/Kyiv",
        unit_system="metric",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    tokens = login.json()
    return {
        "user": admin,
        "tokens": tokens,
        "headers": {"Authorization": f"Bearer {tokens['access_token']}"},
    }