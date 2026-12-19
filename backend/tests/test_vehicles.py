from fastapi.testclient import TestClient


def test_list_seeded_vehicles(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.get("/api/vehicles", headers=admin_headers)
    assert response.status_code == 200
    vehicles = response.json()
    assert len(vehicles) == 3
    ids = {vehicle["id"] for vehicle in vehicles}
    assert ids == {"VEH-001", "VEH-002", "VEH-003"}
    assert all(vehicle["status"] is not None for vehicle in vehicles)


def test_vehicle_detail_and_not_found(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    found = client.get("/api/vehicles/VEH-001", headers=admin_headers)
    assert found.status_code == 200
    assert found.json()["id"] == "VEH-001"

    missing = client.get("/api/vehicles/VEH-999", headers=admin_headers)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_location_returns_seed_position(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    response = client.get("/api/vehicles/VEH-001/location", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["latitude"] is not None
    assert body["longitude"] is not None
    assert body["stale"] is True  # no telemetry yet
    assert body["security_status"] == "UNLOCKED"


def test_history_empty_initially(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.get("/api/vehicles/VEH-001/history", headers=admin_headers)
    assert response.status_code == 200
    assert response.json() == {"vehicle_id": "VEH-001", "points": [], "total": 0}


def test_create_vehicle_role_checks(client: TestClient, operator_headers, viewer_headers) -> None:
    payload = {
        "id": "VEH-010",
        "name": "Test Vehicle",
        "plate_number": "TEST-010",
        "make": "Test",
        "model": "Sim",
        "year": 2025,
        "color": "Blue",
    }
    forbidden = client.post("/api/vehicles", json=payload, headers=viewer_headers)
    assert forbidden.status_code == 403

    created = client.post("/api/vehicles", json=payload, headers=operator_headers)
    assert created.status_code == 201
    assert created.json()["id"] == "VEH-010"

    duplicate = client.post("/api/vehicles", json=payload, headers=operator_headers)
    assert duplicate.status_code == 409


def test_vehicles_require_authentication(client: TestClient) -> None:
    assert client.get("/api/vehicles").status_code == 401
