import json

import pytest
from pydantic import ValidationError

from app.schemas.telemetry import TelemetryPayload
from app.services.mqtt_service import mqtt_service


def _valid_payload() -> dict:
    return {
        "vehicle_id": "VEH-001",
        "latitude": 37.7955,
        "longitude": -122.3937,
        "speed": 42.0,
        "timestamp": "2025-01-01T12:00:00Z",
        "gps_valid": True,
        "ignition_status": "ON",
        "security_status": "UNLOCKED",
        "simulation_status": "normal",
        "heading": 90.0,
        "network_connected": True,
        "message_id": "mqtt-msg-1",
    }


def test_valid_payload_roundtrip() -> None:
    payload = TelemetryPayload.model_validate(_valid_payload())
    assert payload.vehicle_id == "VEH-001"
    assert payload.ignition_status.value == "ON"
    encoded = payload.model_dump_json()
    assert TelemetryPayload.model_validate_json(encoded) == payload


@pytest.mark.parametrize(
    "overrides",
    [
        {"latitude": 91},
        {"longitude": -181},
        {"latitude": float("nan")},
        {"speed": -1},
        {"speed": 500},
        {"vehicle_id": "x"},
        {"vehicle_id": "bad id with spaces"},
        {"timestamp": "2101-01-01T00:00:00Z"},
        {"ignition_status": "MAYBE"},
        {"security_status": "OPEN"},
    ],
)
def test_invalid_payloads_rejected(overrides: dict) -> None:
    payload = _valid_payload()
    payload.update(overrides)
    with pytest.raises(ValidationError):
        TelemetryPayload.model_validate(payload)


def test_missing_required_fields_rejected() -> None:
    payload = _valid_payload()
    del payload["latitude"]
    with pytest.raises(ValidationError):
        TelemetryPayload.model_validate(payload)


def test_extra_fields_are_ignored() -> None:
    payload = _valid_payload()
    payload["firmware"] = "esp32-sim-1.0"
    parsed = TelemetryPayload.model_validate(payload)
    assert not hasattr(parsed, "firmware")


def test_publish_without_broker_returns_false() -> None:
    # MQTT is disabled in the test environment.
    assert mqtt_service.publish("vehicle/VEH-001/telemetry", {"test": True}) is False


def test_payload_json_is_serialisable() -> None:
    payload = TelemetryPayload.model_validate(_valid_payload())
    raw = json.dumps(payload.model_dump(mode="json"))
    assert '"vehicle_id": "VEH-001"' in raw
