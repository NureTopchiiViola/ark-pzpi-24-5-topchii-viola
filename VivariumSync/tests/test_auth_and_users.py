"""Тести healthcheck, автентифікації, ротації токенів, i18n та прав GDPR."""

from fastapi.testclient import TestClient

from Task2.VivariumSync.tests.conftest import register_and_login


def test_health_check(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["server_time_utc"].endswith("Z")


def test_register_duplicate_email_returns_409_localized(client: TestClient) -> None:
    payload = {
        "email": "dup@example.com",
        "password": "Password123!",
        "locale": "uk",
        "timezone": "Europe/Kyiv",
        "unit_system": "metric",
    }
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201
    assert "password_hash" not in first.json()

    second_uk = client.post(
        "/api/v1/auth/register",
        json=payload,
        headers={"Accept-Language": "uk"},
    )
    assert second_uk.status_code == 409
    assert second_uk.json()["code"] == "CONFLICT"
    assert "електронної пошти" in second_uk.json()["message"]

    second_en = client.post(
        "/api/v1/auth/register",
        json=payload,
        headers={"Accept-Language": "en"},
    )
    assert second_en.status_code == 409
    assert "already exists" in second_en.json()["message"]


def test_login_refresh_rotation_and_logout(client: TestClient) -> None:
    ctx = register_and_login(client, email="flow@example.com")
    old_refresh = ctx["tokens"]["refresh_token"]

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    assert new_tokens["refresh_token"] != old_refresh

    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert reused.status_code == 401

    logout_resp = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert logout_resp.status_code == 204

    after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401


def test_profile_update_gdpr_export_and_delete(client: TestClient) -> None:
    ctx = register_and_login(client, email="gdpr@example.com")
    headers = ctx["headers"]

    upd = client.patch(
        "/api/v1/users/me",
        json={"locale": "en", "unit_system": "imperial", "timezone": "UTC"},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["unit_system"] == "imperial"
    assert upd.json()["timezone"] == "UTC"

    created_t = client.post(
        "/api/v1/terrariums",
        json={"name": "GDPR Terrarium", "species": "Gecko", "timezone": "UTC"},
        headers=headers,
    )
    assert created_t.status_code == 201

    export_resp = client.get("/api/v1/users/me/export", headers=headers)
    assert export_resp.status_code == 200
    data = export_resp.json()
    assert data["user"]["email"] == "gdpr@example.com"
    assert len(data["terrariums"]) == 1

    deleted = client.delete("/api/v1/users/me", headers=headers)
    assert deleted.status_code == 204

    me_after = client.get("/api/v1/users/me", headers=headers)
    assert me_after.status_code == 401