"""Unit tests for the Product model's computed properties."""

from decimal import Decimal

from app.models.product import Product


def test_formatted_price_uses_product_price():
    product = Product(price=Decimal("19.5"))

    assert product.formatted_price == "$19.50"


def test_formatted_price_handles_zero_price():
    product = Product(price=Decimal("0"))

    assert product.formatted_price == "$0.00"
