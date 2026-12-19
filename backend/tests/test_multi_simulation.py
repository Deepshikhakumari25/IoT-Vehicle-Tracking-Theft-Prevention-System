from fastapi.testclient import TestClient

from tests.helpers import wait_for


def _start(client: TestClient, headers: dict[str, str], vehicle_id: str):
    return client.post(
        "/api/simulation/start",
        json={
            "vehicle_id": vehicle_id,
            "route_id": "sf-embarcadero",
            "speed_kmh": 36,
            "simulation_speed": 1,
        },
        headers=headers,
    )


def _history_total(client: TestClient, headers: dict[str, str], vehicle_id: str) -> int:
    return client.get(f"/api/vehicles/{vehicle_id}/history", headers=headers).json()["total"]


def _sessions(client: TestClient, headers: dict[str, str]) -> dict[str, dict]:
    rows = client.get("/api/simulation/sessions", headers=headers).json()
    return {row["vehicle_id"]: row for row in rows}


def test_two_vehicles_simulate_concurrently(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    assert _start(client, operator_headers, "VEH-001").status_code == 200
    assert _start(client, operator_headers, "VEH-002").status_code == 200

    sessions = _sessions(client, operator_headers)
    assert sessions["VEH-001"]["state"] == "running"
    assert sessions["VEH-002"]["state"] == "running"

    assert wait_for(
        lambda: _history_total(client, operator_headers, "VEH-001") >= 2
        and _history_total(client, operator_headers, "VEH-002") >= 2,
        timeout=12,
    )

    # Pause only VEH-001.
    paused = client.post(
        "/api/simulation/pause", json={"vehicle_id": "VEH-001"}, headers=operator_headers
    )
    assert paused.status_code == 200
    assert paused.json()["vehicle_id"] == "VEH-001"
    sessions = _sessions(client, operator_headers)
    assert sessions["VEH-001"]["state"] == "paused"
    assert sessions["VEH-002"]["state"] == "running"

    resumed = client.post(
        "/api/simulation/resume", json={"vehicle_id": "VEH-001"}, headers=operator_headers
    )
    assert resumed.status_code == 200
    assert resumed.json()["state"] == "running"

    # Stop only VEH-001.
    stopped = client.post(
        "/api/simulation/stop", json={"vehicle_id": "VEH-001"}, headers=operator_headers
    )
    assert stopped.status_code == 200
    sessions = _sessions(client, operator_headers)
    assert sessions["VEH-001"]["state"] == "stopped"
    assert sessions["VEH-002"]["state"] == "running"

    # Stop everything.
    client.post("/api/simulation/stop", headers=operator_headers)
    sessions = _sessions(client, operator_headers)
    assert all(row["state"] == "stopped" for row in sessions.values())


def test_same_vehicle_cannot_start_twice(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    assert _start(client, operator_headers, "VEH-001").status_code == 200
    duplicate = _start(client, operator_headers, "VEH-001")
    assert duplicate.status_code == 409


def test_status_filter_by_vehicle(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    _start(client, operator_headers, "VEH-002")
    status = client.get(
        "/api/simulation/status", params={"vehicle_id": "VEH-002"}, headers=operator_headers
    )
    assert status.status_code == 200
    assert status.json()["vehicle_id"] == "VEH-002"
    assert status.json()["state"] == "running"


def test_scenario_targets_specific_session(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    _start(client, operator_headers, "VEH-001")
    _start(client, operator_headers, "VEH-002")
    response = client.post(
        "/api/simulation/scenario",
        json={"scenario": "gps_loss", "vehicle_id": "VEH-002", "duration_ticks": 5},
        headers=operator_headers,
    )
    assert response.status_code == 200
    assert response.json()["vehicle_id"] == "VEH-002"
    assert response.json()["gps_valid"] is False
    sessions = _sessions(client, operator_headers)
    assert sessions["VEH-001"]["gps_valid"] is True


def test_pause_unknown_vehicle_returns_404(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/simulation/pause", json={"vehicle_id": "VEH-999"}, headers=operator_headers
    )
    assert response.status_code == 404
