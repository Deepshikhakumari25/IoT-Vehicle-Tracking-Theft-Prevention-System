import json

from fastapi.testclient import TestClient

from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD
from tests.helpers import access_token


def test_websocket_snapshot_and_ping(client: TestClient) -> None:
    token = access_token(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    with client.websocket_connect(f"/ws/live?token={token}") as websocket:
        snapshot = json.loads(websocket.receive_text())
        assert snapshot["event"] == "snapshot"
        assert len(snapshot["data"]["vehicles"]) == 3
        assert "simulation" in snapshot["data"]

        websocket.send_text("ping")
        pong = json.loads(websocket.receive_text())
        assert pong["event"] == "pong"


def test_websocket_rejects_invalid_token(client: TestClient) -> None:
    with client.websocket_connect("/ws/live?token=invalid") as websocket:
        error = json.loads(websocket.receive_text())
        assert error["event"] == "error"
        assert error["data"]["message"] == "Unauthorized"
