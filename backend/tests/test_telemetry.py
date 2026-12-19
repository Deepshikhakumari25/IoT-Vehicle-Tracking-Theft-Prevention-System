from fastapi.testclient import TestClient

from tests.helpers import ingest, telemetry_payload


def test_ingest_persists_and_updates_location(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    response = ingest(client, operator_headers, message_id="msg-001")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["accepted"] is True
    assert body["duplicate"] is False
    assert body["telemetry_id"] is not None

    history = client.get("/api/vehicles/VEH-001/history", headers=operator_headers).json()
    assert history["total"] == 1
    point = history["points"][0]
    assert point["latitude"] == 37.7998
    assert point["simulation_status"] == "normal"

    location = client.get("/api/vehicles/VEH-001/location", headers=operator_headers).json()
    assert location["latitude"] == 37.7998
    assert location["stale"] is False
    assert location["is_online"] is True


def test_duplicate_message_id_is_idempotent(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    first = ingest(client, operator_headers, message_id="duplicate-msg")
    assert first.json()["accepted"] is True

    second = ingest(client, operator_headers, message_id="duplicate-msg")
    assert second.status_code == 200
    assert second.json()["accepted"] is False
    assert second.json()["duplicate"] is True

    history = client.get("/api/vehicles/VEH-001/history", headers=operator_headers).json()
    assert history["total"] == 1


def test_invalid_coordinates_rejected(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    for latitude, longitude in ((91, 0), (-91, 0), (0, 181), (0, -181)):
        response = ingest(
            client, operator_headers, latitude=latitude, longitude=longitude
        )
        assert response.status_code == 422, (latitude, longitude)
        assert response.json()["error"]["code"] == "validation_error"


def test_invalid_timestamp_rejected(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    response = ingest(client, operator_headers, timestamp="2101-01-01T00:00:00Z")
    assert response.status_code == 422


def test_unknown_vehicle_returns_404(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    response = ingest(client, operator_headers, vehicle_id="VEH-999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_viewer_cannot_ingest_telemetry(
    client: TestClient, viewer_headers: dict[str, str]
) -> None:
    response = client.post("/api/telemetry", json=telemetry_payload(), headers=viewer_headers)
    assert response.status_code == 403


def test_history_pagination_and_ordering(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    for index in range(5):
        response = ingest(
            client,
            operator_headers,
            message_id=f"ordered-{index}",
            latitude=37.7955 + index * 0.0001,
            timestamp=f"2025-01-01T00:0{index}:00Z",
        )
        assert response.status_code == 200

    page = client.get(
        "/api/vehicles/VEH-001/history", params={"limit": 2, "offset": 0}, headers=operator_headers
    ).json()
    assert page["total"] == 5
    assert len(page["points"]) == 2
    timestamps = [point["timestamp"] for point in page["points"]]
    assert timestamps == sorted(timestamps)  # chronological


def test_vehicle_analytics_after_telemetry(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    ingest(client, operator_headers, message_id="a-1", latitude=37.7955, longitude=-122.3937)
    ingest(client, operator_headers, message_id="a-2", latitude=37.7965, longitude=-122.3937)

    analytics = client.get("/api/vehicles/VEH-001/analytics", headers=operator_headers)
    assert analytics.status_code == 200
    body = analytics.json()
    assert body["telemetry_count"] == 2
    assert body["distance_km"] > 0.1
    assert body["max_speed_kmh"] > 0
    assert body["alerts_by_severity"]["critical"] == 0
