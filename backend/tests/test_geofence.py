import pytest
from fastapi.testclient import TestClient

from app.services.geo import haversine_m, validate_coordinates
from tests.helpers import alerts_for, ingest


def test_haversine_known_distances() -> None:
    # One degree of longitude at the equator is ~111.19 km.
    equator = haversine_m(0.0, 0.0, 0.0, 1.0)
    assert equator == pytest.approx(111_195, rel=0.001)

    # Distance is symmetric and zero for identical points.
    a = haversine_m(37.7955, -122.3937, 37.8087, -122.4098)
    b = haversine_m(37.8087, -122.4098, 37.7955, -122.3937)
    assert a == pytest.approx(b, rel=1e-9)
    assert haversine_m(10.0, 20.0, 10.0, 20.0) == pytest.approx(0.0, abs=1e-9)

    # San Francisco -> London is roughly 8,630 km.
    sf_london = haversine_m(37.7749, -122.4194, 51.5074, -0.1278) / 1000
    assert sf_london == pytest.approx(8630, rel=0.02)


def test_coordinate_validation() -> None:
    assert validate_coordinates(37.7, -122.4)
    assert validate_coordinates(0.0, 0.0)
    assert not validate_coordinates(None, 10)
    assert not validate_coordinates(10, None)
    assert not validate_coordinates(91, 0)
    assert not validate_coordinates(0, -181)
    assert not validate_coordinates(float("nan"), 0)
    assert not validate_coordinates(float("inf"), 0)


def test_haversine_rejects_invalid_coordinates() -> None:
    with pytest.raises(ValueError):
        haversine_m(100, 0, 0, 0)
    with pytest.raises(ValueError):
        haversine_m(0, 0, 0, float("nan"))


def _geofence_alerts(client: TestClient, headers: dict[str, str]) -> list[dict]:
    return [
        alert
        for alert in alerts_for(client, headers)
        if alert["alert_type"] == "geofence_exit"
    ]


def test_geofence_exit_alert_with_latch_and_hysteresis(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    center_lat, center_lon = 37.7955, -122.3937  # seeded geofence (radius 200 m)

    inside = ingest(client, operator_headers, latitude=center_lat, longitude=center_lon)
    assert inside.status_code == 200
    assert _geofence_alerts(client, operator_headers) == []

    outside = ingest(client, operator_headers, latitude=37.8075, longitude=center_lon)
    assert outside.status_code == 200
    assert outside.json()["alerts_created"] >= 1
    assert len(_geofence_alerts(client, operator_headers)) == 1

    # Still outside: latched, no duplicate alert.
    ingest(client, operator_headers, latitude=37.8080, longitude=center_lon)
    assert len(_geofence_alerts(client, operator_headers)) == 1

    # Back inside (within radius - hysteresis) re-arms the latch.
    ingest(client, operator_headers, latitude=center_lat, longitude=center_lon)
    # Leaving again produces a fresh alert.
    ingest(client, operator_headers, latitude=37.8075, longitude=center_lon)
    assert len(_geofence_alerts(client, operator_headers)) == 2


def test_stale_gps_reading_is_ignored_for_geofence(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    response = ingest(
        client,
        operator_headers,
        latitude=37.8075,
        longitude=-122.3937,
        timestamp="2020-01-01T00:00:00Z",
        message_id="stale-gps",
    )
    assert response.status_code == 200
    assert _geofence_alerts(client, operator_headers) == []


def test_invalid_gps_fix_is_ignored_for_geofence(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    ingest(
        client,
        operator_headers,
        latitude=37.8075,
        longitude=-122.3937,
        gps_valid=False,
        message_id="invalid-fix",
    )
    assert _geofence_alerts(client, operator_headers) == []
