"""Integration tests for consistent API error responses."""

from fastapi.testclient import TestClient

from app.main import app


def test_http_errors_use_standard_error_envelope():
    client = TestClient(app)

    response = client.get("/v1/customers/999999")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "HTTP_404",
            "message": "Customer with ID 999999 not found",
            "details": None,
        }
    }


def test_validation_errors_use_standard_error_envelope():
    client = TestClient(app)

    response = client.get("/v1/customers/?page=0")

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["message"] == "Request validation failed"
    assert body["error"]["details"]
    assert body["error"]["details"][0]["location"][-1] == "page"


def test_unexpected_errors_return_safe_server_error():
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
    assert response.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred.",
            "details": None,
        }
    }
    assert "internal database details" not in response.text
