from fastapi.testclient import TestClient

from app.core.config import settings
from tests.helpers import alerts_for, ingest


def _types(alerts: list[dict]) -> set[str]:
    return {alert["alert_type"] for alert in alerts}


def test_movement_while_locked_and_ignition_tamper(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    lock = client.post(
        "/api/vehicles/VEH-001/control/lock", json={}, headers=operator_headers
    )
    assert lock.status_code == 200
    assert lock.json()["security_status"] == "LOCKED"

    response = ingest(
        client,
        operator_headers,
        security_status="LOCKED",
        ignition_status="ON",
        speed=65,
        message_id="theft-1",
    )
    assert response.status_code == 200

    alerts = alerts_for(client, operator_headers)
    types = _types(alerts)
    assert "movement_while_locked" in types
    assert "ignition_tamper" in types
    movement = next(a for a in alerts if a["alert_type"] == "movement_while_locked")
    assert movement["severity"] == "critical"
    assert movement["is_acknowledged"] is False
    assert movement["latitude"] is not None


def test_ignition_tamper_only_on_transition(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    client.post("/api/vehicles/VEH-001/control/lock", json={}, headers=operator_headers)
    # Ignition OFF while locked, zero speed, no displacement.
    ingest(
        client,
        operator_headers,
        security_status="LOCKED",
        ignition_status="OFF",
        speed=0,
        latitude=37.7955,
        longitude=-122.3937,
        message_id="ign-1",
    )
    assert "ignition_tamper" not in _types(alerts_for(client, operator_headers))

    ingest(
        client,
        operator_headers,
        security_status="LOCKED",
        ignition_status="ON",
        speed=0,
        latitude=37.7955,
        longitude=-122.3937,
        message_id="ign-2",
    )
    assert "ignition_tamper" in _types(alerts_for(client, operator_headers))


def test_ignition_tamper_when_locking_a_moving_vehicle(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    # Establish a moving, unlocked vehicle first.
    ingest(
        client,
        operator_headers,
        security_status="UNLOCKED",
        ignition_status="ON",
        speed=40,
        message_id="moving-1",
    )
    client.post("/api/vehicles/VEH-001/control/lock", json={}, headers=operator_headers)
    ingest(
        client,
        operator_headers,
        security_status="LOCKED",
        ignition_status="ON",
        speed=40,
        message_id="moving-2",
    )
    types = _types(alerts_for(client, operator_headers))
    assert "ignition_tamper" in types
    assert "movement_while_locked" in types


def test_gps_loss_alert_after_streak(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    for index in range(1, 4):
        ingest(
            client,
            operator_headers,
            gps_valid=False,
            message_id=f"gps-loss-{index}",
        )
        gps_alerts = [
            alert
            for alert in alerts_for(client, operator_headers)
            if alert["alert_type"] == "gps_signal_loss"
        ]
        assert len(gps_alerts) == (1 if index >= 3 else 0)

    # Further invalid fixes do not spam duplicates.
    ingest(client, operator_headers, gps_valid=False, message_id="gps-loss-4")
    gps_alerts = [
        alert
        for alert in alerts_for(client, operator_headers)
        if alert["alert_type"] == "gps_signal_loss"
    ]
    assert len(gps_alerts) == 1


def test_network_reconnect_alert(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    ingest(
        client,
        operator_headers,
        network_connected=False,
        message_id="net-down",
    )
    assert "network_reconnect" not in _types(alerts_for(client, operator_headers))

    ingest(
        client,
        operator_headers,
        network_connected=True,
        message_id="net-up",
    )
    assert "network_reconnect" in _types(alerts_for(client, operator_headers))


def test_alert_cooldown_prevents_duplicates(
    client: TestClient,
    operator_headers: dict[str, str],
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "alert_cooldown_seconds", 3600)
    client.post("/api/vehicles/VEH-001/control/lock", json={}, headers=operator_headers)
    for index in range(3):
        ingest(
            client,
            operator_headers,
            security_status="LOCKED",
            ignition_status="ON",
            speed=50,
            message_id=f"cooldown-{index}",
        )
    movement = [
        alert
        for alert in alerts_for(client, operator_headers)
        if alert["alert_type"] == "movement_while_locked"
    ]
    assert len(movement) == 1


def test_alert_acknowledgement(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    client.post("/api/vehicles/VEH-001/control/lock", json={}, headers=operator_headers)
    ingest(
        client,
        operator_headers,
        security_status="LOCKED",
        ignition_status="ON",
        speed=55,
        message_id="ack-1",
    )
    alert = alerts_for(client, operator_headers)[0]
    assert alert["is_acknowledged"] is False

    ack = client.post(
        f"/api/alerts/{alert['id']}/acknowledge",
        json={"note": "investigated in simulation"},
        headers=operator_headers,
    )
    assert ack.status_code == 200
    assert ack.json()["is_acknowledged"] is True
    assert ack.json()["acknowledged_at"] is not None
    assert ack.json()["details"]["acknowledgement_note"] == "investigated in simulation"
