from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["mqtt"] == "disabled"  # MQTT_ENABLED=false in tests
    assert body["simulation"] in {"idle", "stopped"}
    assert body["timestamp"].endswith("Z")


def test_openapi_documents_required_endpoints(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    paths = set(spec["paths"])
    required = {
        "/api/health",
        "/api/vehicles",
        "/api/vehicles/{vehicle_id}",
        "/api/vehicles/{vehicle_id}/location",
        "/api/vehicles/{vehicle_id}/history",
        "/api/vehicles/{vehicle_id}/analytics",
        "/api/alerts",
        "/api/notifications",
        "/api/simulation/status",
        "/api/simulation/start",
        "/api/simulation/pause",
        "/api/simulation/resume",
        "/api/simulation/stop",
        "/api/simulation/scenario",
        "/api/vehicles/{vehicle_id}/control/lock",
        "/api/vehicles/{vehicle_id}/control/unlock",
        "/api/auth/login",
    }
    assert required <= paths
    assert spec["info"]["title"]
