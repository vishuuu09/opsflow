"""Integration tests for Product API endpoints."""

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


def test_create_product():
    """Test creating a new product."""
    client = TestClient(app)
    product_data = {
        "name": "Widget Classic",
        "description": "The classic widget, our best seller",
        "sku": "WIDGET-001",
        "price": 29.99,
        "cost_price": 12.50,
        "stock_quantity": 100,
        "is_active": True,
        "is_featured": True,
        "category": "Widgets",
        "supplier": "Acme Corp",
    }
    response = client.post("/v1/products/", json=product_data)
    assert response.status_code == 201
    data = response.json()
    assert data["product"]["name"] == "Widget Classic"
    assert data["product"]["sku"] == "WIDGET-001"


def test_create_product_duplicate_sku():
    """Test creating product with duplicate SKU fails."""
    client = TestClient(app)

    # First create
    client.post("/v1/products/", json={
        "name": "Widget 1",
        "sku": "DUP-SKU",
        "price": 10.0,
    })

    # Try to create duplicate
    response = client.post("/v1/products/", json={
        "name": "Widget 2",
        "sku": "DUP-SKU",
        "price": 20.0,
    })
    assert response.status_code == 400  # or 409


def test_list_products():
    """Test listing products."""
    client = TestClient(app)
    response = client.get("/v1/products/")
    assert response.status_code == 200
    data = response.json()
    assert "products" in data
    assert "total" in data
    assert "page" in data
    assert "size" in data
    assert "pages" in data


def test_list_products_with_search():
    """Test listing products with search query."""
    client = TestClient(app)
    response = client.get("/v1/products/?search=Widget")
    assert response.status_code == 200


def test_list_products_with_category():
    """Test listing products with category filter."""
    client = TestClient(app)
    response = client.get("/v1/products/?category=Widgets")
    assert response.status_code == 200


def test_list_products_with_price_filter():
    """Test listing products with price filters."""
    client = TestClient(app)
    response = client.get("/v1/products/?min_price=10.0&max_price=50.0")
    assert response.status_code == 200


def test_list_products_with_stock_filter():
    """Test listing products with stock filter."""
    client = TestClient(app)
    response = client.get("/v1/products/?min_stock=50")
    assert response.status_code == 200

@pytest.mark.parametrize(
    "query",
    [
        "sort_by=unknown",
        "sort_order=sideways",
        "min_price=50&max_price=10",
    ],
)
def test_list_products_rejects_invalid_search_parameters(query):
    """Test product listing rejects unsupported sort and invalid price ranges."""
    client = TestClient(app)
    response = client.get(f"/v1/products/?{query}")
    assert response.status_code == 422


def test_get_product():
    """Test getting a specific product."""
    client = TestClient(app)

    # Create first
    create_resp = client.post("/v1/products/", json={
        "name": "Test Product",
        "sku": "TEST-001",
        "price": 19.99,
    })
    product_id = create_resp.json()["product"]["id"]

    # Get it back
    response = client.get(f"/v1/products/{product_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["product"]["name"] == "Test Product"


def test_get_nonexistent_product():
    """Test getting a product that doesn't exist."""
    client = TestClient(app)
    response = client.get("/v1/products/9999")
    assert response.status_code == 404


def test_update_product():
    """Test updating a product."""
    client = TestClient(app)

    # Create
    create_resp = client.post("/v1/products/", json={
        "name": "Original Product",
        "sku": "ORIG-SKU",
        "price": 15.0,
    })
    product_id = create_resp.json()["product"]["id"]

    # Update
    response = client.put(f"/v1/products/{product_id}", json={
        "price": 25.0,
        "is_featured": True,
    })
    assert response.status_code == 200
    data = response.json()
    assert data["product"]["price"] == 25.0


def test_delete_product():
    """Test deleting a product."""
    client = TestClient(app)

    # Create
    create_resp = client.post("/v1/products/", json={
        "name": "To Be Deleted",
        "sku": "DELETE-SKU",
        "price": 5.0,
    })
    product_id = create_resp.json()["product"]["id"]

    # Delete
    response = client.delete(f"/v1/products/{product_id}")
    assert response.status_code == 204

    # Verify deleted
    response = client.get(f"/v1/products/{product_id}")
    assert response.status_code == 404