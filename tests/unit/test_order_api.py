"""Regression tests for order API inventory validation."""

import asyncio

import pytest
from fastapi import HTTPException

from app.api.orders import create_order, _locked_products_statement, _decrement_inventory
from app.models.customer import Customer
from app.models.product import Product
from app.schemas.order import OrderCreate, OrderItemCreate


def _create_customer_and_product(db_session, stock_quantity=10):
    customer = Customer(name="Test Customer", email="order-test@example.com")
    product = Product(
        name="Test Product",
        sku="ORDER-TEST-001",
        price=12.50,
        stock_quantity=stock_quantity,
        is_active=True,
    )
    db_session.add_all([customer, product])
    db_session.flush()
    return customer, product


def test_order_rejects_duplicate_lines_that_exceed_available_stock(db_session):
    customer, product = _create_customer_and_product(db_session, stock_quantity=6)
    order_data = OrderCreate(
        customer_id=customer.id,
        items=[
            OrderItemCreate(product_id=product.id, quantity=4),
            OrderItemCreate(product_id=product.id, quantity=3),
        ],
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(create_order(order_data, db_session))

    assert exc_info.value.status_code == 400
    assert "available: 6" in exc_info.value.detail
    assert "requested: 7" in exc_info.value.detail
    db_session.refresh(product)
    assert product.stock_quantity == 6


def test_order_accepts_duplicate_lines_when_combined_quantity_is_in_stock(db_session):
    customer, product = _create_customer_and_product(db_session, stock_quantity=10)
    order_data = OrderCreate(
        customer_id=customer.id,
        items=[
            OrderItemCreate(product_id=product.id, quantity=2),
            OrderItemCreate(product_id=product.id, quantity=3),
        ],
    )

    response = asyncio.run(create_order(order_data, db_session))

    db_session.refresh(product)
    assert product.stock_quantity == 5
    assert len(response.items) == 2
    assert [item.quantity for item in response.items] == [2, 3]
    assert response.subtotal == pytest.approx(62.5)
    assert response.total == pytest.approx(68.75)


def test_order_table_declares_indexes_for_common_list_queries():
    """Keep indexes aligned with customer/status/date and total order queries."""
    from app.models.order import Order

    indexes = {
        index.name: tuple(column.name for column in index.columns)
        for index in Order.__table__.indexes
    }

    assert indexes["ix_orders_customer_created"] == ("customer_id", "created_at")
    assert indexes["ix_orders_status_created"] == ("status", "created_at")
    assert indexes["ix_orders_total"] == ("total",)



def test_order_inventory_query_locks_rows_in_stable_order():
    """PostgreSQL order creation should lock inventory rows consistently."""
    from sqlalchemy.dialects import postgresql

    statement = _locked_products_statement([9, 2, 5])
    compiled = str(statement.compile(dialect=postgresql.dialect()))

    assert "FOR UPDATE" in compiled
    assert "ORDER BY products.id" in compiled



def test_inventory_decrement_is_atomic_and_never_goes_negative(db_session):
    customer, product = _create_customer_and_product(db_session, stock_quantity=5)

    _decrement_inventory(db_session, {product.id: 3})
    db_session.refresh(product)

    assert product.stock_quantity == 2


def test_inventory_decrement_rejects_stale_stock_and_preserves_quantity(db_session):
    customer, product = _create_customer_and_product(db_session, stock_quantity=2)

    with pytest.raises(HTTPException) as exc_info:
        _decrement_inventory(db_session, {product.id: 3})

    assert exc_info.value.status_code == 400
    assert "available: 2" in exc_info.value.detail
    db_session.refresh(product)
    assert product.stock_quantity == 2


def test_inventory_decrement_rolls_back_earlier_product_updates_on_failure(db_session):
    customer = Customer(name="Atomic Customer", email="atomic-order@example.com")
    first = Product(
        name="First Product", sku="ATOMIC-001", price=10.0,
        stock_quantity=5, is_active=True,
    )
    second = Product(
        name="Second Product", sku="ATOMIC-002", price=10.0,
        stock_quantity=1, is_active=True,
    )
    db_session.add_all([customer, first, second])
    db_session.flush()

    with pytest.raises(HTTPException):
        _decrement_inventory(db_session, {first.id: 2, second.id: 3})

    db_session.refresh(first)
    db_session.refresh(second)
    assert first.stock_quantity == 5
    assert second.stock_quantity == 1
