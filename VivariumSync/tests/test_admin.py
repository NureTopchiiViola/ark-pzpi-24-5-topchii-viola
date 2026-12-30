"""Тести адміністративних операцій, RBAC, аудиту та метаданих TLS-сертифікатів."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from Task2.VivariumSync.tests.conftest import create_admin_and_login, register_and_login
from Task2.VivariumSync.tests.test_terrariums_and_iot import BASE_PROFILE


def test_admin_rbac_user_deactivation_templates_certs_and_501(
    client: TestClient,
    db_session: Session,
) -> None:
    owner = register_and_login(client, email="user@example.com")
    admin = create_admin_and_login(client, db_session, email="root@example.com")

    # Звичайний власник не має доступу до /admin/*
    assert client.get("/api/v1/admin/users", headers=owner["headers"]).status_code == 403
    assert client.post("/api/v1/admin/backups", headers=owner["headers"]).status_code == 403

    # Системний шаблон створюється лише адміністратором
    tpl_resp = client.post(
        "/api/v1/admin/reference-profiles",
        json=BASE_PROFILE,
        headers=admin["headers"],
    )
    assert tpl_resp.status_code == 201
    tpl = tpl_resp.json()
    assert tpl["is_template"] is True
    assert tpl["created_by_user_id"] is None

    # Власник не може змінювати системний шаблон
    assert (
        client.patch(
            f"/api/v1/profiles/{tpl['id']}",
            json={"name": "Hacked"},
            headers=owner["headers"],
        ).status_code
        == 403
    )

    # Метадані TLS-сертифікатів
    cert_payload = {
        "subject": "CN=localhost",
        "issuer": "CN=VivariumSync Dev CA",
        "fingerprint_sha256": "b" * 64,
        "valid_from_utc": "2026-01-01T00:00:00Z",
        "valid_until_utc": "2027-01-01T00:00:00Z",
        "status": "active",
    }
    cert = client.post("/api/v1/admin/certificates", json=cert_payload, headers=admin["headers"])
    assert cert.status_code == 201
    cert_id = cert.json()["id"]

    dup_cert = client.post("/api/v1/admin/certificates", json=cert_payload, headers=admin["headers"])
    assert dup_cert.status_code == 409

    upd_cert = client.patch(
        f"/api/v1/admin/certificates/{cert_id}",
        json={"status": "expiring"},
        headers=admin["headers"],
    )
    assert upd_cert.status_code == 200
    assert upd_cert.json()["status"] == "expiring"

    # Деактивація користувача відкликає його refresh-токени
    owner_id = owner["user"]["id"]
    deact = client.patch(
        f"/api/v1/admin/users/{owner_id}",
        json={"is_active": False},
        headers=admin["headers"],
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False
    assert client.get("/api/v1/users/me", headers=owner["headers"]).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": owner["tokens"]["refresh_token"]},
        ).status_code
        == 401
    )

    # Запис про дію має бути у журналі аудиту
    logs = client.get(
        "/api/v1/admin/audit-logs?action=admin.user_update",
        headers=admin["headers"],
    )
    assert logs.status_code == 200
    assert logs.json()["total"] == 1

    # Зарезервовані адмін-контракти ЛР №3 -> 501
    assert client.post("/api/v1/admin/backups", headers=admin["headers"]).status_code == 501
    assert (
        client.post("/api/v1/admin/backups/b1/restore", headers=admin["headers"]).status_code == 501
    )
    assert client.get("/api/v1/admin/export", headers=admin["headers"]).status_code == 501
    assert client.post("/api/v1/admin/import", headers=admin["headers"]).status_code == 501