from fastapi.testclient import TestClient


def test_lock_and_unlock_flow(client: TestClient, operator_headers: dict[str, str]) -> None:
    lock = client.post(
        "/api/vehicles/VEH-001/control/lock",
        json={"reason": "unit test"},
        headers=operator_headers,
    )
    assert lock.status_code == 200, lock.text
    body = lock.json()
    assert body["security_status"] == "LOCKED"
    assert body["command"]["command"] == "LOCK"
    assert body["command"]["status"] == "ACKNOWLEDGED"
    assert body["mqtt_published"] is False  # MQTT disabled in tests
    assert "simulated" in body["message"].lower()
    assert "immobilizer" in body["message"].lower()

    vehicle = client.get("/api/vehicles/VEH-001", headers=operator_headers).json()
    assert vehicle["security_status"] == "LOCKED"

    unlock = client.post(
        "/api/vehicles/VEH-001/control/unlock", json={}, headers=operator_headers
    )
    assert unlock.status_code == 200
    assert unlock.json()["security_status"] == "UNLOCKED"

    commands = client.get("/api/vehicles/VEH-001/commands", headers=operator_headers)
    assert commands.status_code == 200
    assert [command["command"] for command in commands.json()] == ["UNLOCK", "LOCK"]


def test_viewer_cannot_control_vehicle(
    client: TestClient, viewer_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/vehicles/VEH-001/control/lock", json={}, headers=viewer_headers
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


def test_control_unknown_vehicle(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/vehicles/NOPE/control/lock", json={}, headers=operator_headers
    )
    assert response.status_code == 404


def test_control_is_audited(
    client: TestClient, operator_headers: dict[str, str], admin_headers: dict[str, str]
) -> None:
    client.post("/api/vehicles/VEH-001/control/lock", json={}, headers=operator_headers)
    audit = client.get("/api/audit-logs", headers=admin_headers).json()
    actions = {entry["action"] for entry in audit}
    assert "vehicle.control.lock" in actions


def test_viewer_cannot_read_audit_logs(
    client: TestClient, viewer_headers: dict[str, str]
) -> None:
    response = client.get("/api/audit-logs", headers=viewer_headers)
    assert response.status_code == 403
