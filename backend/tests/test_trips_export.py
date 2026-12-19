import csv
import io
import json

from fastapi.testclient import TestClient

from tests.helpers import ingest


def test_trip_is_created_and_completed(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    ingest(
        client,
        operator_headers,
        ignition_status="ON",
        speed=40,
        latitude=37.7955,
        longitude=-122.3937,
        message_id="trip-1",
    )
    ingest(
        client,
        operator_headers,
        ignition_status="OFF",
        speed=0,
        latitude=37.7965,
        longitude=-122.3937,
        message_id="trip-2",
    )
    response = client.get("/api/vehicles/VEH-001/trips", headers=operator_headers)
    assert response.status_code == 200
    trips = response.json()
    assert len(trips) == 1
    assert trips[0]["status"] == "completed"
    assert trips[0]["ended_at"] is not None
    assert trips[0]["distance_km"] > 0


def test_export_geojson(client: TestClient, operator_headers: dict[str, str]) -> None:
    ingest(client, operator_headers, message_id="export-1")
    ingest(client, operator_headers, message_id="export-2", latitude=37.8000)
    response = client.get(
        "/api/vehicles/VEH-001/history/export?format=geojson", headers=operator_headers
    )
    assert response.status_code == 200
    assert "application/geo+json" in response.headers["content-type"]
    assert "attachment" in response.headers["content-disposition"]
    body = response.json()
    assert body["type"] == "FeatureCollection"
    assert len(body["features"]) == 3  # 1 line + 2 points
    line = body["features"][0]
    assert line["geometry"]["type"] == "LineString"
    # GeoJSON order is [longitude, latitude].
    assert line["geometry"]["coordinates"][0][0] == -122.3974
    assert line["geometry"]["coordinates"][0][1] == 37.7998
    assert "VEH-001-history.geojson" in response.headers["content-disposition"]


def test_export_csv(client: TestClient, operator_headers: dict[str, str]) -> None:
    ingest(client, operator_headers, message_id="csv-1")
    ingest(client, operator_headers, message_id="csv-2")
    response = client.get(
        "/api/vehicles/VEH-001/history/export?format=csv", headers=operator_headers
    )
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0][:3] == ["timestamp", "latitude", "longitude"]
    assert len(rows) == 3  # header + 2 samples
    assert float(rows[1][1]) == 37.7998


def test_export_respects_time_filters(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    ingest(
        client,
        operator_headers,
        message_id="time-1",
        timestamp="2025-01-01T10:00:00Z",
        latitude=37.7955,
    )
    ingest(
        client,
        operator_headers,
        message_id="time-2",
        timestamp="2025-01-01T11:00:00Z",
        latitude=37.8055,
    )
    response = client.get(
        "/api/vehicles/VEH-001/history/export?format=geojson&since=2025-01-01T10:30:00Z",
        headers=operator_headers,
    )
    body = response.json()
    points = [f for f in body["features"] if f["geometry"]["type"] == "Point"]
    assert len(points) == 1
    assert points[0]["geometry"]["coordinates"][1] == 37.8055


def test_export_invalid_format_and_unknown_vehicle(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    invalid = client.get(
        "/api/vehicles/VEH-001/history/export?format=xml", headers=operator_headers
    )
    assert invalid.status_code == 422

    missing = client.get(
        "/api/vehicles/VEH-999/history/export?format=geojson", headers=operator_headers
    )
    assert missing.status_code == 404


def test_export_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/vehicles/VEH-001/history/export").status_code == 401


def test_empty_export_is_valid_geojson(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    response = client.get(
        "/api/vehicles/VEH-001/history/export?format=geojson", headers=operator_headers
    )
    assert response.status_code == 200
    assert json.loads(response.text) == {"type": "FeatureCollection", "features": []}
