"""Integration tests for JWT authentication and role-based authorization."""

from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.core.security import authorize_api_request, hash_password
from app.main import app
from app.models.user import User


def _create_user(username: str, role: str, active: bool = True) -> None:
    with SessionLocal() as db:
        db.add(
            User(
                username=username,
                password_hash=hash_password("correct-horse-battery-staple"),
                role=role,
                is_active=active,
            )
        )
        db.commit()


def _enable_real_authorization() -> None:
    # Existing business tests focus on endpoint behavior; these tests exercise the real guard.
    app.dependency_overrides.pop(authorize_api_request, None)


def _login(client: TestClient, username: str) -> str:
    response = client.post(
        "/v1/auth/token",
        json={"username": username, "password": "correct-horse-battery-staple"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_business_routes_reject_missing_bearer_token():
    _enable_real_authorization()
    _create_user("auth-viewer", "viewer")
    client = TestClient(app)

    response = client.get("/v1/customers/")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_returns_token_and_me_returns_public_account():
    _enable_real_authorization()
    _create_user("auth-admin", "admin")
    client = TestClient(app)

    token = _login(client, "auth-admin")
    response = client.get(
        "/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["username"] == "auth-admin"
    assert response.json()["role"] == "admin"
    assert "password_hash" not in response.json()


def test_invalid_password_and_inactive_user_cannot_login():
    _enable_real_authorization()
    _create_user("auth-inactive", "viewer", active=False)
    client = TestClient(app)

    wrong_password = client.post(
        "/v1/auth/token",
        json={"username": "auth-inactive", "password": "wrong-password"},
    )
    inactive_user = client.post(
        "/v1/auth/token",
        json={"username": "auth-inactive", "password": "correct-horse-battery-staple"},
    )

    assert wrong_password.status_code == 401
    assert inactive_user.status_code == 401


def test_viewer_can_read_but_cannot_write_or_delete():
    _enable_real_authorization()
    _create_user("auth-reader", "viewer")
    client = TestClient(app)
    token = _login(client, "auth-reader")
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/v1/customers/", headers=headers).status_code == 200
    assert client.post(
        "/v1/customers/",
        headers=headers,
        json={"name": "Blocked", "email": "blocked@example.com"},
    ).status_code == 403
    assert client.delete("/v1/customers/1", headers=headers).status_code == 403


def test_operator_can_write_but_cannot_delete():
    _enable_real_authorization()
    _create_user("auth-operator", "operator")
    client = TestClient(app)
    token = _login(client, "auth-operator")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/v1/customers/",
        headers=headers,
        json={"name": "Operator Created", "email": "operator@example.com"},
    )
    assert created.status_code == 201
    customer_id = created.json()["customer"]["id"]
    assert client.delete(
        f"/v1/customers/{customer_id}", headers=headers
    ).status_code == 403


def test_admin_can_delete_records():
    _enable_real_authorization()
    _create_user("auth-superuser", "admin")
    client = TestClient(app)
    token = _login(client, "auth-superuser")
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/v1/customers/",
        headers=headers,
        json={"name": "Admin Created", "email": "admin@example.com"},
    )
    assert created.status_code == 201
    customer_id = created.json()["customer"]["id"]
    assert client.delete(
        f"/v1/customers/{customer_id}", headers=headers
    ).status_code == 204
