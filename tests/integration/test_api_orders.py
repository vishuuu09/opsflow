"""Integration tests for Order API search and filter validation."""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__) + "/../..")

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize(
    "query",
    [
        "customer_id=0",
        "min_total=-1",
        "max_total=-1",
        "sort_by=unknown",
        "sort_order=sideways",
        "start_date=not-a-date",
        "end_date=not-a-date",
        "min_total=100&max_total=50",
        "start_date=2026-12-10T00:00:00&end_date=2026-12-09T00:00:00",
    ],
)
def test_list_orders_rejects_invalid_search_parameters(query):
    """Invalid order filters should return HTTP 422, not be ignored."""
    client = TestClient(app)

    response = client.get(f"/v1/orders/?{query}")

    assert response.status_code == 422


@pytest.mark.parametrize(
    "query",
    [
        "sort_by=order_number&sort_order=asc",
        "sort_by=created_at&sort_order=desc",
        "min_total=10&max_total=100",
        "start_date=2026-12-01T00:00:00&end_date=2026-12-31T23:59:59",
        "customer_id=1&page=1&size=25",
    ],
)
def test_list_orders_accepts_valid_search_parameters(query):
    """Supported order filters and sorting options should remain usable."""
    client = TestClient(app)

    response = client.get(f"/v1/orders/?{query}")

    assert response.status_code == 200
    data = response.json()
    assert "orders" in data
    assert "total" in data
    assert "page" in data
    assert "size" in data


def test_list_orders_does_not_query_order_items_per_order():
    """Order summaries should not trigger unused per-order item queries."""
    from sqlalchemy import event

    from app.core.database import engine

    client = TestClient(app)
    customer_response = client.post(
        "/v1/customers/",
        json={"name": "Query Count Customer", "email": "query-count@example.com"},
    )
    assert customer_response.status_code == 201
    customer_id = customer_response.json()["customer"]["id"]

    product_response = client.post(
        "/v1/products/",
        json={
            "name": "Query Count Product",
            "sku": "QUERY-COUNT-001",
            "price": 10.0,
            "stock_quantity": 10,
        },
    )
    assert product_response.status_code == 201
    product_id = product_response.json()["product"]["id"]

    for _ in range(2):
        order_response = client.post(
            "/v1/orders/",
            json={
                "customer_id": customer_id,
                "items": [{"product_id": product_id, "quantity": 1}],
            },
        )
        assert order_response.status_code == 201

    item_selects = []

    def count_item_queries(connection, cursor, statement, parameters, context, executemany):
        if "from order_items" in statement.lower():
            item_selects.append(statement)

    event.listen(engine, "before_cursor_execute", count_item_queries)
    try:
        response = client.get("/v1/orders/?size=10")
    finally:
        event.remove(engine, "before_cursor_execute", count_item_queries)

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert len(response.json()["orders"]) == 2
    assert item_selects == []
