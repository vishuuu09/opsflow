"""Pydantic schemas for Order."""

from datetime import datetime
from typing import Literal, Optional, List
from pydantic import BaseModel, Field


class OrderItemCreate(BaseModel):
    """Schema for creating an order item."""

    product_id: int = Field(..., description="Product ID")
    quantity: int = Field(
        1, ge=1, description="Quantity of the product (must be >= 1)"
    )

    class Config:
        schema_extra = {
            "example": {
                "product_id": 1,
                "quantity": 2,
            }
        }


class OrderItemInDB(BaseModel):
    """Schema for order item database representation."""

    id: int
    product_id: int
    quantity: int
    unit_price: float
    total_price: float

    class Config:
        from_attributes = True


class OrderItemResponse(BaseModel):
    """Schema for order item API response."""

    item: OrderItemInDB

    class Config:
        schema_extra = {
            "example": {
                "item": {
                    "id": 1,
                    "product_id": 1,
                    "quantity": 2,
                    "unit_price": 29.99,
                    "total_price": 59.98,
                }
            }
        }


class OrderCreate(BaseModel):
    """Schema for creating a new order."""

    customer_id: int = Field(..., description="Customer ID")
    items: List[OrderItemCreate] = Field(
        ..., min_items=1, description="List of order items (must have at least 1 item)"
    )
    shipping_address: Optional[str] = Field(
        None, description="Shipping address"
    )
    shipping_city: Optional[str] = Field(None, description="Shipping city")
    shipping_state: Optional[str] = Field(
        None, description="Shipping state or province"
    )
    shipping_postal_code: Optional[str] = Field(
        None, description="Shipping postal code"
    )
    shipping_country: Optional[str] = Field(
        None, description="Shipping country"
    )
    notes: Optional[str] = Field(None, description="Order notes")

    class Config:
        schema_extra = {
            "example": {
                "customer_id": 1,
                "items": [
                    {"product_id": 1, "quantity": 2},
                    {"product_id": 2, "quantity": 1},
                ],
                "shipping_address": "123 Main St",
                "shipping_city": "Springfield",
                "notes": "Customer request for express shipping",
            }
        }


class OrderUpdate(BaseModel):
    """Schema for updating order information."""

    status: Optional[str] = Field(
        None, description="Order status"
    )
    notes: Optional[str] = Field(None, description="Order notes")

    class Config:
        schema_extra = {
            "example": {
                "status": "shipped",
            }
        }


class OrderInDB(BaseModel):
    """Schema for order database representation."""

    id: int
    order_number: str
    customer_id: int
    status: str
    subtotal: float
    tax: float
    total: float
    payment_status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OrderWithItemsInDB(BaseModel):
    """Schema for order with items database representation."""

    id: int
    order_number: str
    customer_id: int
    status: str
    subtotal: float
    tax: float
    total: float
    payment_status: str
    items: List[OrderItemInDB] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OrderResponse(BaseModel):
    """Schema for order API response."""

    order: OrderInDB

    class Config:
        schema_extra = {
            "example": {
                "order": {
                    "id": 1,
                    "order_number": "ORD-001",
                    "customer_id": 1,
                    "status": "pending",
                    "total": 89.98,
                }
            }
        }


class OrderListResponse(BaseModel):
    """Schema for paginated order list response."""

    orders: List[OrderInDB]
    total: int
    page: int
    size: int
    pages: int

    class Config:
        schema_extra = {
            "example": {
                "orders": [
                    {
                        "id": 1,
                        "order_number": "ORD-001",
                        "customer_id": 1,
                        "status": "pending",
                        "total": 89.98,
                    }
                ],
                "total": 1,
                "page": 1,
                "size": 50,
                "pages": 1,
            }
        }


class OrderSearchParams(BaseModel):
    """Schema for order search and filter parameters."""

    query: Optional[str] = Field(
        None, max_length=50, description="Search query for order number"
    )
    customer_id: Optional[int] = Field(
        None, ge=1, description="Filter by customer ID"
    )
    status: Optional[str] = Field(
        None, description="Filter by order status"
    )
    min_total: Optional[float] = Field(
        None, ge=0, description="Minimum total filter"
    )
    max_total: Optional[float] = Field(
        None, ge=0, description="Maximum total filter"
    )
    start_date: Optional[datetime] = Field(
        None, description="Start date filter (ISO 8601 datetime)"
    )
    end_date: Optional[datetime] = Field(
        None, description="End date filter (ISO 8601 datetime)"
    )
    sort_by: Optional[Literal["order_number", "created_at", "total"]] = Field(
        None, description="Sort field (order_number, created_at, total)"
    )
    sort_order: Literal["asc", "desc"] = Field(
        "desc", description="Sort order (asc or desc)"
    )
    page: int = Field(1, ge=1, description="Page number")
    size: int = Field(50, ge=1, le=1000, description="Page size")

    class Config:
        schema_extra = {
            "example": {
                "status": "pending",
                "min_total": 50.0,
                "page": 1,
                "size": 20,
            }
        }