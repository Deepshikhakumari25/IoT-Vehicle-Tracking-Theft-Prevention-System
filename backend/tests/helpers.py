"""Test helpers: auth, telemetry factories and polling."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi.testclient import TestClient


def login(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def access_token(client: TestClient, email: str, password: str) -> str:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def telemetry_payload(vehicle_id: str = "VEH-001", **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "vehicle_id": vehicle_id,
        "latitude": 37.7998,
        "longitude": -122.3974,
        "speed": 42.5,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "gps_valid": True,
        "ignition_status": "ON",
        "security_status": "UNLOCKED",
        "simulation_status": "normal",
        "heading": 45.0,
        "network_connected": True,
        "message_id": f"test-{uuid.uuid4().hex[:12]}",
    }
    payload.update(overrides)
    return payload


def ingest(client: TestClient, headers: dict[str, str], **overrides: Any):
    payload = telemetry_payload(**overrides)
    return client.post("/api/telemetry", json=payload, headers=headers)


def wait_for(predicate: Callable[[], bool], timeout: float = 8.0, interval: float = 0.05) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return False


def alerts_for(client: TestClient, headers: dict[str, str], vehicle_id: str = "VEH-001") -> list[dict]:
    response = client.get("/api/alerts", params={"vehicle_id": vehicle_id}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()
