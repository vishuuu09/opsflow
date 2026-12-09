"""Integration tests for Customer API endpoints."""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__) + '/../..')

import pytest
from fastapi.testclient import TestClient
from app.main import app


def test_root_endpoint():
    """Test root API endpoint."""
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert data["message"] == "Welcome to OpsFlow API"


def test_health_endpoint():
    """Test health check endpoint."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_create_customer():
    """Test creating a new customer."""
    client = TestClient(app)
    customer_data = {
        "name": "John Doe",
        "email": "john@example.com",
        "phone": "+1-555-0123",
        "address": "123 Main St",
        "city": "Springfield",
        "state": "IL",
        "postal_code": "62701",
        "country": "USA",
    }
    response = client.post("/v1/customers/", json=customer_data)
    assert response.status_code == 201
    data = response.json()
    assert data["customer"]["name"] == "John Doe"
    assert data["customer"]["email"] == "john@example.com"


def test_create_customer_duplicate_email():
    """Test creating customer with duplicate email fails."""
    client = TestClient(app)

    # First create
    client.post("/v1/customers/", json={
        "name": "John Doe",
        "email": "john@example.com",
    })

    # Try to create duplicate
    response = client.post("/v1/customers/", json={
        "name": "John Duplicate",
        "email": "john@example.com",
    })
    assert response.status_code == 400  # or 409


def test_list_customers():
    """Test listing customers."""
    client = TestClient(app)
    response = client.get("/v1/customers/")
    assert response.status_code == 200
    data = response.json()
    assert "customers" in data
    assert "total" in data
    assert "page" in data
    assert "size" in data
    assert "pages" in data


def test_list_customers_active_filter():
    """Test listing customers with active filter."""
    client = TestClient(app)
    response = client.get("/v1/customers/?is_active=True")
    assert response.status_code == 200

@pytest.mark.parametrize(
    "query",
    ["page=0", "size=0", "size=1001"],
)
def test_list_customers_rejects_invalid_pagination(query):
    """Test customer pagination rejects values outside supported bounds."""
    client = TestClient(app)
    response = client.get(f"/v1/customers/?{query}")
    assert response.status_code == 422


def test_get_customer():
    """Test getting a specific customer."""
    client = TestClient(app)

    # Create first
    create_resp = client.post("/v1/customers/", json={
        "name": "Jane Smith",
        "email": "jane@example.com",
    })
    customer_id = create_resp.json()["customer"]["id"]

    # Get it back
    response = client.get(f"/v1/customers/{customer_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["customer"]["name"] == "Jane Smith"


def test_get_nonexistent_customer():
    """Test getting a customer that doesn't exist."""
    client = TestClient(app)
    response = client.get("/v1/customers/9999")
    assert response.status_code == 404


def test_update_customer():
    """Test updating a customer."""
    client = TestClient(app)

    # Create
    create_resp = client.post("/v1/customers/", json={
        "name": "Original Name",
        "email": "original@example.com",
    })
    customer_id = create_resp.json()["customer"]["id"]

    # Update
    response = client.put(f"/v1/customers/{customer_id}", json={
        "name": "Updated Name",
    })
    assert response.status_code == 200
    data = response.json()
    assert data["customer"]["name"] == "Updated Name"


def test_delete_customer():
    """Test deleting a customer."""
    client = TestClient(app)

    # Create
    create_resp = client.post("/v1/customers/", json={
        "name": "To Be Deleted",
        "email": "delete@example.com",
    })
    customer_id = create_resp.json()["customer"]["id"]

    # Delete
    response = client.delete(f"/v1/customers/{customer_id}")
    assert response.status_code == 204

    # Verify deleted
    response = client.get(f"/v1/customers/{customer_id}")
    assert response.status_code == 404