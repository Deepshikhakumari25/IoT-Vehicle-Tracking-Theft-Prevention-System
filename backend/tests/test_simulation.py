import time

from fastapi.testclient import TestClient

from tests.helpers import alerts_for, wait_for


def _start(client: TestClient, headers: dict[str, str], **overrides):
    payload = {
        "vehicle_id": "VEH-001",
        "route_id": "sf-embarcadero",
        "speed_kmh": 36,
        "simulation_speed": 1,
        **overrides,
    }
    return client.post("/api/simulation/start", json=payload, headers=headers)


def test_routes_endpoint_lists_three_routes(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    response = client.get("/api/simulation/routes", headers=admin_headers)
    assert response.status_code == 200
    routes = response.json()
    assert len(routes) == 3
    assert {route["id"] for route in routes} == {
        "sf-embarcadero",
        "sf-golden-gate",
        "sf-mission",
    }
    assert all(route["distance_km"] > 1 for route in routes)


def test_simulation_full_lifecycle(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    started = _start(client, operator_headers)
    assert started.status_code == 200, started.text
    assert started.json()["state"] == "running"
    assert started.json()["route_name"] == "Embarcadero Waterfront Loop"
    assert started.json()["mqtt_connected"] is False  # MQTT disabled in tests

    # The local fallback ingests telemetry directly into the database.
    assert wait_for(
        lambda: client.get(
            "/api/vehicles/VEH-001/history", headers=operator_headers
        ).json()["total"]
        >= 2
    )

    paused = client.post("/api/simulation/pause", headers=operator_headers)
    assert paused.status_code == 200
    assert paused.json()["state"] == "paused"
    time.sleep(0.2)
    tick_after_pause = client.get(
        "/api/simulation/status", headers=operator_headers
    ).json()["tick"]
    time.sleep(0.3)
    tick_later = client.get("/api/simulation/status", headers=operator_headers).json()["tick"]
    assert tick_later == tick_after_pause

    resumed = client.post("/api/simulation/resume", headers=operator_headers)
    assert resumed.status_code == 200
    assert resumed.json()["state"] == "running"

    stopped = client.post("/api/simulation/stop", headers=operator_headers)
    assert stopped.status_code == 200
    assert stopped.json()["state"] == "stopped"


def test_theft_scenario_generates_alerts(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    assert _start(client, operator_headers).status_code == 200
    response = client.post(
        "/api/simulation/scenario",
        json={"scenario": "theft"},
        headers=operator_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["mode"] == "theft"
    assert "theft" in response.json()["active_scenarios"]

    assert wait_for(
        lambda: any(
            alert["alert_type"] == "movement_while_locked"
            for alert in alerts_for(client, operator_headers)
        ),
        timeout=10,
    )
    vehicle = client.get("/api/vehicles/VEH-001", headers=operator_headers).json()
    assert vehicle["security_status"] == "LOCKED"


def test_gps_loss_and_network_scenarios(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    assert _start(client, operator_headers).status_code == 200

    gps = client.post(
        "/api/simulation/scenario",
        json={"scenario": "gps_loss", "duration_ticks": 5},
        headers=operator_headers,
    )
    assert gps.status_code == 200
    assert gps.json()["gps_valid"] is False
    assert gps.json()["mode"] == "gps_loss"

    restore = client.post(
        "/api/simulation/scenario",
        json={"scenario": "gps_restore"},
        headers=operator_headers,
    )
    assert restore.json()["gps_valid"] is True

    network = client.post(
        "/api/simulation/scenario",
        json={"scenario": "network_disconnect", "duration_ticks": 5},
        headers=operator_headers,
    )
    assert network.json()["network_connected"] is False


def test_start_validation_errors(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    invalid_route = _start(client, operator_headers, route_id="does-not-exist")
    assert invalid_route.status_code == 422

    unknown_vehicle = _start(client, operator_headers, vehicle_id="VEH-999")
    assert unknown_vehicle.status_code == 404


def test_double_start_conflicts(client: TestClient, operator_headers: dict[str, str]) -> None:
    assert _start(client, operator_headers).status_code == 200
    second = _start(client, operator_headers)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "conflict"


def test_pause_without_simulation_conflicts(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    response = client.post("/api/simulation/pause", headers=operator_headers)
    assert response.status_code == 409


def test_viewer_cannot_control_simulation(
    client: TestClient, viewer_headers: dict[str, str]
) -> None:
    response = _start(client, viewer_headers)
    assert response.status_code == 403
