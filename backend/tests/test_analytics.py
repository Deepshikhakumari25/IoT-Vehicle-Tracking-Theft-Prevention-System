from fastapi.testclient import TestClient

from tests.helpers import ingest


def test_fleet_overview_counts(client: TestClient, operator_headers: dict[str, str]) -> None:
    ingest(client, operator_headers, message_id="an-1")
    ingest(client, operator_headers, message_id="an-2")

    response = client.get("/api/analytics/overview", headers=operator_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["vehicle_count"] == 3
    assert body["online_count"] == 1
    assert body["telemetry_count"] == 2
    assert body["total_distance_km"] > 0
    assert set(body["alerts_by_severity"]) == {"info", "low", "medium", "high", "critical"}


def test_overview_requires_auth(client: TestClient) -> None:
    assert client.get("/api/analytics/overview").status_code == 401
