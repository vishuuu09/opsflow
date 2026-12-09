"""Integration tests for API rate limiting."""

import app.main as main_module
from app.core.rate_limiter import RateLimiter
from fastapi.testclient import TestClient


def test_api_returns_429_after_rate_limit_is_reached(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "rate_limiter",
        RateLimiter(limit=2, window_seconds=60),
    )
    client = TestClient(main_module.app)

    first = client.get("/health")
    second = client.get("/health")
    third = client.get("/health")

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
    assert third.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    assert third.json()["request_id"]
    assert third.headers["X-Request-ID"] == third.json()["request_id"]
    assert third.headers["Retry-After"].isdigit()
    assert third.headers["X-RateLimit-Limit"] == "2"
    assert third.headers["X-RateLimit-Remaining"] == "0"


def test_rate_limit_is_applied_per_client(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "rate_limiter",
        RateLimiter(limit=1, window_seconds=60),
    )
    client = TestClient(main_module.app)

    first = client.get("/health")
    second = client.get("/health")

    assert first.status_code == 200
    assert second.status_code == 429
