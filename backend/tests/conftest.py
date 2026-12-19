"""Shared test configuration.

Environment variables are set *before* the application is imported so the
test process uses an isolated SQLite database, a fixed JWT secret, fast bcrypt
rounds and no MQTT connection.
"""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile
from pathlib import Path

TEST_DIR = Path(tempfile.mkdtemp(prefix="vtp-tests-"))
TEST_DB = TEST_DIR / "test.db"
atexit.register(shutil.rmtree, TEST_DIR, ignore_errors=True)

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["JWT_SECRET"] = "test-jwt-secret-not-for-production-0123456789"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["MQTT_ENABLED"] = "false"
os.environ["SEED_ADMIN_EMAIL"] = "admin@test.io"
os.environ["SEED_ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["SIMULATION_TICK_SECONDS"] = "0.05"
os.environ["ALERT_COOLDOWN_SECONDS"] = "0"
os.environ["TELEMETRY_STALE_SECONDS"] = "300"
os.environ["GPS_LOSS_ALERT_AFTER"] = "3"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed_database  # noqa: E402
from app.services import geofence_service  # noqa: E402
from app.services.simulation_manager import simulation_manager  # noqa: E402
from tests.helpers import login  # noqa: E402

ADMIN_EMAIL = "admin@test.io"
ADMIN_PASSWORD = "AdminPass123!"
OPERATOR_EMAIL = "operator@test.io"
VIEWER_EMAIL = "viewer@test.io"
USER_PASSWORD = "UserPass123!"


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def fresh_database(client: TestClient):
    """Recreate and reseed the schema before every test."""
    try:
        simulation_manager.stop()
    except Exception:
        pass
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_database()
    geofence_service.reset_state()
    yield
    try:
        simulation_manager.stop()
    except Exception:
        pass
    geofence_service.reset_state()


@pytest.fixture
def admin_headers(client: TestClient) -> dict[str, str]:
    return login(client, ADMIN_EMAIL, ADMIN_PASSWORD)


def _create_user_and_login(
    client: TestClient, admin_headers: dict[str, str], email: str, role: str
) -> dict[str, str]:
    response = client.post(
        "/api/auth/register",
        json={"email": email, "full_name": f"Test {role}", "password": USER_PASSWORD, "role": role},
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    return login(client, email, USER_PASSWORD)


@pytest.fixture
def operator_headers(client: TestClient, admin_headers: dict[str, str]) -> dict[str, str]:
    return _create_user_and_login(client, admin_headers, OPERATOR_EMAIL, "operator")


@pytest.fixture
def viewer_headers(client: TestClient, admin_headers: dict[str, str]) -> dict[str, str]:
    return _create_user_and_login(client, admin_headers, VIEWER_EMAIL, "viewer")
