"""Тести доменної логіки: тераріуми, IDOR, i18n-сортування, IoT, команди та 501."""

from fastapi.testclient import TestClient

from Task2.VivariumSync.tests.conftest import register_and_login

BASE_PROFILE = {
    "name": "Desert Gecko",
    "temp_warm_min": 30,
    "temp_warm_max": 34,
    "temp_cold_min": 22,
    "temp_cold_max": 25,
    "humidity_min": 30,
    "humidity_max": 50,
    "lux_min": 0,
    "lux_max": 600,
    "hysteresis_h": 1.5,
    "allowed_ventilation_modes": ["off", "auto", "low"],
    "lid_open_max_sec": 120,
    "care_instructions_text": "Keep gradient stable.",
}


def test_profile_validation_and_ukrainian_sorting(client: TestClient) -> None:
    ctx = register_and_login(client, email="sort@example.com")
    headers = ctx["headers"]

    bad = {**BASE_PROFILE, "temp_warm_min": 35, "temp_warm_max": 30}
    resp_bad = client.post("/api/v1/profiles", json=bad, headers=headers)
    assert resp_bad.status_code == 422
    assert resp_bad.json()["code"] == "VALIDATION_ERROR"

    for name in ("Ігуана", "Еублефар", "Агама", "Ґекон"):
        resp = client.post(
            "/api/v1/terrariums",
            json={"name": name, "timezone": "Europe/Kyiv"},
            headers=headers,
        )
        assert resp.status_code == 201

    listed = client.get(
        "/api/v1/terrariums?sort_by=name&order=asc",
        headers={**headers, "Accept-Language": "uk"},
    )
    assert listed.status_code == 200
    body = listed.json()
    assert [item["name"] for item in body["items"]] == [
        "Агама",
        "Ґекон",
        "Еублефар",
        "Ігуана",
    ]
    assert body["lang"] == "uk"
    assert body["dir"] == "ltr"


def test_idor_protection_returns_403_in_english(client: TestClient) -> None:
    owner_a = register_and_login(client, email="alice@example.com")
    owner_b = register_and_login(client, email="bob@example.com")

    created = client.post(
        "/api/v1/terrariums",
        json={"name": "Alice Vivarium", "timezone": "UTC"},
        headers=owner_a["headers"],
    )
    assert created.status_code == 201
    terrarium_id = created.json()["id"]

    forbidden = client.get(
        f"/api/v1/terrariums/{terrarium_id}",
        headers={**owner_b["headers"], "Accept-Language": "en"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "FORBIDDEN"
    assert forbidden.json()["message"] == "You do not have permission to access this resource."


def test_end_to_end_iot_commands_observations_and_alerts(client: TestClient) -> None:
    owner = register_and_login(client, email="iot@example.com")
    headers = owner["headers"]

    profile_resp = client.post("/api/v1/profiles", json=BASE_PROFILE, headers=headers)
    assert profile_resp.status_code == 201
    profile_id = profile_resp.json()["id"]

    terr_resp = client.post(
        "/api/v1/terrariums",
        json={"name": "Main", "species": "Eublepharis", "timezone": "Europe/Kyiv"},
        headers=headers,
    )
    assert terr_resp.status_code == 201
    terr_id = terr_resp.json()["id"]

    assign = client.put(
        f"/api/v1/terrariums/{terr_id}/profile",
        json={"condition_profile_id": profile_id},
        headers=headers,
    )
    assert assign.status_code == 200

    warm = client.post(
        f"/api/v1/terrariums/{terr_id}/zones",
        json={"code": "warm", "name": "Тепла зона", "calibration_offset": 0},
        headers=headers,
    )
    cold = client.post(
        f"/api/v1/terrariums/{terr_id}/zones",
        json={"code": "cold", "name": "Холодна зона", "calibration_offset": 0},
        headers=headers,
    )
    assert warm.status_code == 201 and cold.status_code == 201
    warm_id, cold_id = warm.json()["id"], cold.json()["id"]

    dup_zone = client.post(
        f"/api/v1/terrariums/{terr_id}/zones",
        json={"code": "warm", "name": "Дублікат"},
        headers=headers,
    )
    assert dup_zone.status_code == 409

    sched = client.post(
        f"/api/v1/terrariums/{terr_id}/schedules",
        json={
            "start_time_local": "08:00:00",
            "end_time_local": "20:00:00",
            "target_mode": "on",
            "days_of_week": 127,
            "is_enabled": True,
        },
        headers=headers,
    )
    assert sched.status_code == 201

    bad_sched = client.post(
        f"/api/v1/terrariums/{terr_id}/schedules",
        json={
            "start_time_local": "08:00:00",
            "end_time_local": "08:00:00",
            "target_mode": "on",
            "days_of_week": 127,
        },
        headers=headers,
    )
    assert bad_sched.status_code == 422

    dev_resp = client.post(
        f"/api/v1/terrariums/{terr_id}/devices",
        json={"name": "Gateway 1", "firmware_version": "1.0.0", "polling_interval_sec": 10},
        headers=headers,
    )
    assert dev_resp.status_code == 201
    device = dev_resp.json()
    device_id = device["id"]
    old_key = device["api_key"]
    assert old_key.startswith("vs_dev_")

    # Ротація ключа: старий має перестати діяти
    rot = client.post(f"/api/v1/devices/{device_id}/rotate-key", headers=headers)
    assert rot.status_code == 200
    new_key = rot.json()["api_key"]
    assert new_key != old_key
    assert (
        client.get("/api/v1/iot/commands/pending", headers={"X-Device-Key": old_key}).status_code
        == 401
    )
    iot_headers = {"X-Device-Key": new_key}

    # Пакетний прийом телеметрії (1 запис поза межами T і H -> 2 тривоги, 1 sensor_fault -> 1 тривога)
    batch_payload = {
        "records": [
            {
                "zone_id": warm_id,
                "recorded_at_utc": "2026-12-29T10:15:00Z",
                "temperature_c": 29.50,
                "humidity_pct": 58.20,
                "illuminance_lux": 420.0,
                "lid_is_open": False,
                "sensor_fault_code": None,
                "is_buffered": True,
            },
            {
                "zone_id": cold_id,
                "recorded_at_utc": "2026-12-29T10:15:00Z",
                "temperature_c": None,
                "humidity_pct": None,
                "illuminance_lux": 180.0,
                "lid_is_open": False,
                "sensor_fault_code": "SENSOR_STUCK",
                "is_buffered": True,
            },
        ]
    }
    ing = client.post("/api/v1/iot/telemetry/batch", json=batch_payload, headers=iot_headers)
    assert ing.status_code == 201
    assert ing.json()["accepted"] == 2
    assert ing.json()["skipped_duplicates"] == 0
    assert ing.json()["alerts_created"] == 3

    # Змішаний пакет (дублікат + новий валідний запис) перевіряє SAVEPOINT-ідемпотентність
    mixed_payload = {
        "records": [
            batch_payload["records"][0],
            {
                "zone_id": warm_id,
                "recorded_at_utc": "2026-12-29T10:20:00Z",
                "temperature_c": 32.00,
                "humidity_pct": 40.00,
                "illuminance_lux": 430.0,
                "lid_is_open": False,
                "sensor_fault_code": None,
                "is_buffered": False,
            },
        ]
    }
    ing2 = client.post("/api/v1/iot/telemetry/batch", json=mixed_payload, headers=iot_headers)
    assert ing2.status_code == 201
    assert ing2.json()["accepted"] == 1
    assert ing2.json()["skipped_duplicates"] == 1
    assert ing2.json()["alerts_created"] == 0

    # Перевірка конвертації °C -> °F (29.5 °C == 85.1 °F)
    tel_imp = client.get(
        f"/api/v1/terrariums/{terr_id}/telemetry?zone_id={warm_id}&units=imperial&order=asc",
        headers=headers,
    )
    assert tel_imp.status_code == 200
    first_item = tel_imp.json()["items"][0]
    assert first_item["temperature_value"] == 85.1
    assert first_item["temperature_unit"] == "F"

    # Зведений стан тераріуму
    overview = client.get(f"/api/v1/terrariums/{terr_id}/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["active_alerts_count"] == 3
    assert overview.json()["devices_online"] == 1
    assert overview.json()["devices_total"] == 1

    # Закриття сповіщення
    alerts = client.get(
        f"/api/v1/terrariums/{terr_id}/alerts?is_resolved=false",
        headers=headers,
    )
    assert alerts.status_code == 200
    alert_id = alerts.json()["items"][0]["id"]
    resolved = client.patch(
        f"/api/v1/terrariums/{terr_id}/alerts/{alert_id}/resolve",
        headers=headers,
    )
    assert resolved.status_code == 200
    assert resolved.json()["is_resolved"] is True
    assert resolved.json()["resolved_at_utc"] is not None

    # Перевірка забороненого режиму вентиляції та ручної зупинки
    bad_cmd = client.post(
        f"/api/v1/terrariums/{terr_id}/commands",
        json={"device_id": device_id, "command_type": "fan", "payload_json": {"mode": "turbo"}},
        headers=headers,
    )
    assert bad_cmd.status_code == 400
    assert bad_cmd.json()["code"] == "BAD_REQUEST"

    good_cmd = client.post(
        f"/api/v1/terrariums/{terr_id}/commands",
        json={"device_id": device_id, "command_type": "fan", "payload_json": {"mode": "auto"}},
        headers=headers,
    )
    assert good_cmd.status_code == 201
    good_cmd_id = good_cmd.json()["id"]

    stop_resp = client.post(
        f"/api/v1/terrariums/{terr_id}/commands/manual-stop",
        json={"device_id": device_id, "reason": "Тестова перевірка"},
        headers=headers,
    )
    assert stop_resp.status_code == 201
    stop_id = stop_resp.json()["id"]

    pending = client.get("/api/v1/iot/commands/pending", headers=iot_headers)
    assert pending.status_code == 200
    assert len(pending.json()) == 1
    assert pending.json()[0]["id"] == stop_id
    assert pending.json()[0]["status"] == "sent"

    ack = client.post(
        f"/api/v1/iot/commands/{stop_id}/ack",
        json={"status": "acked", "ack_message": "Вимкнено"},
        headers=iot_headers,
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acked"

    cmd_list = client.get(f"/api/v1/terrariums/{terr_id}/commands", headers=headers)
    statuses = {item["id"]: item["status"] for item in cmd_list.json()["items"]}
    assert statuses[good_cmd_id] == "cancelled"
    assert statuses[stop_id] == "acked"

    # CRUD журналу догляду
    obs = client.post(
        f"/api/v1/terrariums/{terr_id}/observations",
        json={
            "event_type": "feeding",
            "note_text": "Згодовано 3 цвіркуни",
            "image_url": "https://example.com/photo.jpg",
            "observed_at_utc": "2026-12-29T11:00:00Z",
        },
        headers=headers,
    )
    assert obs.status_code == 201
    obs_id = obs.json()["id"]
    assert (
        client.patch(
            f"/api/v1/terrariums/{terr_id}/observations/{obs_id}",
            json={"note_text": "Оновлено"},
            headers=headers,
        ).json()["note_text"]
        == "Оновлено"
    )
    assert (
        client.delete(
            f"/api/v1/terrariums/{terr_id}/observations/{obs_id}",
            headers=headers,
        ).status_code
        == 204
    )

    # Зарезервовані контракти ЛР №3 -> 501
    assert (
        client.post(
            f"/api/v1/terrariums/{terr_id}/aggregates/daily/recalculate",
            json={"local_date": "2026-12-29"},
            headers=headers,
        ).status_code
        == 501
    )
    assert (
        client.post(
            f"/api/v1/terrariums/{terr_id}/summaries/generate",
            json={
                "period_start_utc": "2026-12-29T00:00:00Z",
                "period_end_utc": "2026-12-29T23:59:59Z",
            },
            headers=headers,
        ).status_code
        == 501
    )