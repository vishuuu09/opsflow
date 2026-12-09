"""Integration tests for reporting endpoints."""

from datetime import date

from fastapi.testclient import TestClient

from app.main import app


def test_sales_and_product_reports_accept_date_filters():
    """Date filters should work consistently across sales and product reports."""
    client = TestClient(app)
    today = date.today().isoformat()

    customer_response = client.post(
        "/v1/customers/",
        json={"name": "Report Customer", "email": "report-customer@example.com"},
    )
    assert customer_response.status_code == 201
    customer_id = customer_response.json()["customer"]["id"]

    product_response = client.post(
        "/v1/products/",
        json={
            "name": "Report Product",
            "sku": "REPORT-PRODUCT-001",
            "price": 20.0,
            "stock_quantity": 5,
        },
    )
    assert product_response.status_code == 201
    product_id = product_response.json()["product"]["id"]

    order_response = client.post(
        "/v1/orders/",
        json={
            "customer_id": customer_id,
            "items": [{"product_id": product_id, "quantity": 2}],
        },
    )
    assert order_response.status_code == 201

    date_filter = f"start_date={today}&end_date={today}"
    sales_response = client.get(f"/v1/reports/sales/summary?{date_filter}")
    assert sales_response.status_code == 200
    sales = sales_response.json()
    assert sales["total_orders"] == 1
    assert sales["total_sales"] == 44.0
    assert sales["average_order_value"] == 44.0
    assert sales["top_products"] == [{"name": "Report Product", "orders": 1}]

    product_report = client.get(f"/v1/reports/products/analytics?{date_filter}")
    assert product_report.status_code == 200
    product = product_report.json()["product_analytics"][0]
    assert product["name"] == "Report Product"
    assert product["units_sold"] == 2
    assert product["revenue"] == 40.0


def test_customer_growth_report_accepts_date_filters():
    client = TestClient(app)
    response = client.get(
        "/v1/reports/customers/growth?start_date=2026-01-01&end_date=2026-12-31"
    )
    assert response.status_code == 200
    assert "customer_growth" in response.json()


def test_sales_summary_rejects_reversed_date_range():
    client = TestClient(app)
    response = client.get(
        "/v1/reports/sales/summary?start_date=2026-12-10&end_date=2026-12-09"
    )
    assert response.status_code == 422


def test_order_timeline_works_with_sqlite_date_grouping():
    client = TestClient(app)
    response = client.get("/v1/reports/orders/timeline?days=7")
    assert response.status_code == 200
    assert response.json()["period_days"] == 7


def test_order_timeline_rejects_invalid_day_range():
    client = TestClient(app)
    response = client.get("/v1/reports/orders/timeline?days=0")
    assert response.status_code == 422


def test_inventory_alert_threshold_is_configurable_and_validated():
    client = TestClient(app)
    valid_response = client.get("/v1/reports/inventory/alerts?threshold=5")
    assert valid_response.status_code == 200
    assert valid_response.json()["total_alerts"] == 0

    invalid_response = client.get("/v1/reports/inventory/alerts?threshold=-1")
    assert invalid_response.status_code == 422
