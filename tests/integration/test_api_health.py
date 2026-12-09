"""Integration tests for application liveness and database readiness."""

from fastapi.testclient import TestClient

from app.core import database
from app.main import app


def test_legacy_health_endpoint_remains_compatible():
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_liveness_endpoint_reports_alive():
    response = TestClient(app).get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_readiness_endpoint_confirms_database_connection():
    client = TestClient(app)

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok"},
    }


def test_readiness_endpoint_returns_503_when_database_is_unavailable(monkeypatch):
    def fail_to_connect():
        raise RuntimeError("private database connection details")

    monkeypatch.setattr(database.engine, "connect", fail_to_connect)
    client = TestClient(app)

    response = client.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["error"]["code"] == "HTTP_503"
    assert body["error"]["message"] == (
        "Service is not ready because the database is unavailable."
    )
    assert body["request_id"]
    assert response.headers["X-Request-ID"] == body["request_id"]
    assert "private database connection details" not in response.text
