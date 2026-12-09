"""Integration tests for API errors and request tracing."""

from fastapi.testclient import TestClient

from app.main import app


def test_http_errors_use_standard_error_envelope_and_request_id():
    client = TestClient(app)

    response = client.get("/v1/customers/999999")

    assert response.status_code == 404
    body = response.json()
    assert body["error"] == {
        "code": "HTTP_404",
        "message": "Customer with ID 999999 not found",
        "details": None,
    }
    assert body["request_id"]
    assert response.headers["X-Request-ID"] == body["request_id"]


def test_validation_errors_use_standard_error_envelope_and_request_id():
    client = TestClient(app)

    response = client.get("/v1/customers/?page=0")

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["message"] == "Request validation failed"
    assert body["error"]["details"]
    assert body["error"]["details"][0]["location"][-1] == "page"
    assert response.headers["X-Request-ID"] == body["request_id"]


def test_request_id_is_preserved_when_valid():
    client = TestClient(app)
    request_id = "2d931510-d99f-494a-8c67-87feb05e1594"

    response = client.get("/health", headers={"X-Request-ID": request_id})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id


def test_invalid_request_id_is_replaced():
    client = TestClient(app)

    response = client.get("/health", headers={"X-Request-ID": "bad-id"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] != "bad-id"
    assert len(response.headers["X-Request-ID"]) == 36


def test_unexpected_errors_return_safe_server_error_with_request_id():
    async def raise_unexpected_error():
        raise RuntimeError("internal database details")

    app.add_api_route(
        "/__test/unexpected-error",
        raise_unexpected_error,
        methods=["GET"],
    )
    try:
        client = TestClient(app, raise_server_exceptions=False)
        response = client.get("/__test/unexpected-error")
    finally:
        app.router.routes = [
            route
            for route in app.router.routes
            if getattr(route, "path", None) != "/__test/unexpected-error"
        ]

    assert response.status_code == 500
    body = response.json()
    assert body["error"] == {
        "code": "INTERNAL_SERVER_ERROR",
        "message": "An unexpected error occurred.",
        "details": None,
    }
    assert body["request_id"]
    assert response.headers["X-Request-ID"] == body["request_id"]
    assert "internal database details" not in response.text
