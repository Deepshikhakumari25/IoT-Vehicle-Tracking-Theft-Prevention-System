from fastapi.testclient import TestClient

from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD
from tests.helpers import login


def test_login_success_returns_token_and_user(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["expires_in"] > 0
    assert body["user"]["email"] == ADMIN_EMAIL
    assert body["user"]["role"] == "admin"
    assert "hashed_password" not in body["user"]


def test_login_wrong_password_returns_structured_401(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong-password"}
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_error"


def test_login_invalid_email_format_returns_422(client: TestClient) -> None:
    response = client.post("/api/auth/login", json={"email": "not-an-email", "password": "x"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_me_requires_and_accepts_token(client: TestClient) -> None:
    unauthenticated = client.get("/api/auth/me")
    assert unauthenticated.status_code == 401

    headers = login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    response = client.get("/api/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["email"] == ADMIN_EMAIL


def test_invalid_token_rejected(client: TestClient) -> None:
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401


def test_admin_can_register_user_and_duplicate_conflicts(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    payload = {
        "email": "new.user@test.io",
        "full_name": "New User",
        "password": "NewUserPass1!",
        "role": "viewer",
    }
    created = client.post("/api/auth/register", json=payload, headers=admin_headers)
    assert created.status_code == 201
    assert created.json()["email"] == "new.user@test.io"
    assert created.json()["role"] == "viewer"

    duplicate = client.post("/api/auth/register", json=payload, headers=admin_headers)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "conflict"


def test_viewer_cannot_register_users(
    client: TestClient, viewer_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "email": "forbidden@test.io",
            "full_name": "Forbidden User",
            "password": "Forbidden1!",
            "role": "viewer",
        },
        headers=viewer_headers,
    )
    assert response.status_code == 403


def test_short_password_validation(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "email": "short@test.io",
            "full_name": "Short Password",
            "password": "short",
            "role": "viewer",
        },
        headers=admin_headers,
    )
    assert response.status_code == 422
