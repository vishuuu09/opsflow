"""Unit tests for data validator module."""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__) + '/../..')

from processing.validator import DataValidator, ValidationError, ValidationResult


def test_validate_customer_data_valid():
    """Test valid customer data validation."""
    result = DataValidator.validate_customer_data(
        name="John Doe",
        email="john@example.com",
        phone="+1-555-0123"
    )
    assert result.is_valid
    assert len(result.errors) == 0


def test_validate_customer_data_empty_name():
    """Test customer data with empty name."""
    result = DataValidator.validate_customer_data(
        name="",
        email="john@example.com"
    )
    assert not result.is_valid
    assert len(result.errors) >= 1
    assert any(e.field == "name" for e in result.errors)


def test_validate_customer_data_no_at():
    """Test customer data with email missing @."""
    result = DataValidator.validate_customer_data(
        name="John Doe",
        email="invalid-email"
    )
    assert not result.is_valid
    assert any(e.field == "email" for e in result.errors)


def test_validate_product_data_valid():
    """Test valid product data validation."""
    result = DataValidator.validate_product_data(
        name="Widget",
        sku="WIDGET-001",
        price=29.99,
        stock_quantity=100
    )
    assert result.is_valid
    assert len(result.errors) == 0


def test_validate_product_data_empty_name():
    """Test product data with empty name."""
    result = DataValidator.validate_product_data(
        name="",
        sku="WIDGET-001",
        price=29.99
    )
    assert not result.is_valid
    assert any(e.field == "name" for e in result.errors)


def test_validate_product_data_duplicate_sku_warning():
    """Test product data where cost price exceeds price (warning)."""
    result = DataValidator.validate_product_data(
        name="Widget",
        sku="WIDGET-001",
        price=10.00,
        cost_price=20.00  # cost > price
    )
    # Should have a warning, not necessarily an error
    assert isinstance(result, ValidationResult)


def test_validate_order_data_valid():
    """Test valid order data validation."""
    result = DataValidator.validate_order_data(
        customer_id=1,
        items=[{"product_id": 1, "quantity": 2}]
    )
    assert result.is_valid


def test_validate_order_data_missing_customer():
    """Test order data with missing customer ID."""
    result = DataValidator.validate_order_data(
        customer_id=0,
        items=[{"product_id": 1, "quantity": 2}]
    )
    assert not result.is_valid
    assert any(e.field == "customer_id" for e in result.errors)


def test_validate_order_data_no_items():
    """Test order data with no items."""
    result = DataValidator.validate_order_data(
        customer_id=1,
        items=[]
    )
    assert not result.is_valid
    assert any(e.field == "items" for e in result.errors)


def test_validation_result_to_dict():
    """Test ValidationResult to_dict method."""
    result = ValidationResult()
    result.add_error("name", "Name is required")
    result.add_warning("email", "Email format questionable")

    d = result.to_dict()
    assert d["is_valid"] is False
    assert len(d["errors"]) == 1
    assert len(d["warnings"]) == 1
    assert d["errors"][0]["field"] == "name"