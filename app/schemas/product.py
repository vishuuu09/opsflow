"""Pydantic schemas for Product."""

from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr, Json


class ProductCreate(BaseModel):
    """Schema for creating a new product."""

    name: str = Field(..., min_length=1, max_length=150, description="Product name")
    description: Optional[str] = Field(
        None, description="Product description"
    )
    sku: str = Field(
        ..., min_length=1, max_length=100, description="Stock keeping unit (must be unique)"
    )
    price: float = Field(
        ..., gt=0, description="Product price (must be greater than 0)"
    )
    cost_price: Optional[float] = Field(
        None, ge=0, description="Product cost price (must be >= 0)"
    )
    stock_quantity: int = Field(
        0, ge=0, description="Initial stock quantity"
    )
    is_active: bool = Field(True, description="Product active status")
    is_featured: bool = Field(False, description="Whether product is featured")
    category: Optional[str] = Field(
        None, max_length=100, description="Product category"
    )
    supplier: Optional[str] = Field(
        None, max_length=200, description="Product supplier"
    )
    weight: Optional[str] = Field(
        None, max_length=50, description="Product weight"
    )
    dimensions: Optional[str] = Field(
        None, max_length=100, description="Product dimensions"
    )
    metadata: Optional[Json] = Field(
        None, description="Additional product metadata as JSON"
    )

    class Config:
        schema_extra = {
            "example": {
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
                "weight": "0.5 lb",
                "dimensions": "10x5x2 cm",
                "metadata": {"color": "blue", "material": "plastic"},
            }
        }


class ProductUpdate(BaseModel):
    """Schema for updating product information."""

    name: Optional[str] = Field(
        None, min_length=1, max_length=150, description="Product name"
    )
    description: Optional[str] = Field(
        None, description="Product description"
    )
    price: Optional[float] = Field(
        None, gt=0, description="Product price (must be > 0 if provided)"
    )
    cost_price: Optional[float] = Field(
        None, ge=0, description="Product cost price (must be >= 0 if provided)"
    )
    stock_quantity: Optional[int] = Field(
        None, ge=0, description="Product stock quantity (must be >= 0)"
    )
    is_active: Optional[bool] = Field(None, description="Product active status")
    is_featured: Optional[bool] = Field(
        None, description="Whether product is featured"
    )
    category: Optional[str] = Field(
        None, max_length=100, description="Product category"
    )
    supplier: Optional[str] = Field(
        None, max_length=200, description="Product supplier"
    )
    weight: Optional[str] = Field(
        None, max_length=50, description="Product weight"
    )
    dimensions: Optional[str] = Field(
        None, max_length=100, description="Product dimensions"
    )
    metadata: Optional[Json] = Field(
        None, description="Additional product metadata as JSON"
    )

    class Config:
        schema_extra = {
            "example": {
                "price": 34.99,
                "is_featured": True,
            }
        }


class ProductInDB(BaseModel):
    """Schema for product database representation."""

    id: int
    name: str
    description: Optional[str] = None
    sku: str
    price: float
    cost_price: Optional[float] = None
    stock_quantity: int
    is_active: bool
    is_featured: bool
    category: Optional[str] = None
    supplier: Optional[str] = None
    weight: Optional[str] = None
    dimensions: Optional[str] = None
    metadata: Optional[dict] = None
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class ProductResponse(BaseModel):
    """Schema for product API response."""

    product: ProductInDB

    class Config:
        schema_extra = {
            "example": {
                "product": {
                    "id": 1,
                    "name": "Widget Classic",
                    "sku": "WIDGET-001",
                    "price": 29.99,
                    "stock_quantity": 100,
                    "is_active": True,
                    "is_featured": True,
                }
            }
        }


class ProductListResponse(BaseModel):
    """Schema for paginated product list response."""

    products: List[ProductInDB]
    total: int
    page: int
    size: int
    pages: int

    class Config:
        schema_extra = {
            "example": {
                "products": [
                    {
                        "id": 1,
                        "name": "Widget Classic",
                        "sku": "WIDGET-001",
                        "price": 29.99,
                        "is_in_stock": True,
                    }
                ],
                "total": 1,
                "page": 1,
                "size": 50,
                "pages": 1,
            }
        }


class ProductSearchParams(BaseModel):
    """Schema for product search and filter parameters."""

    query: Optional[str] = Field(
        None, max_length=150, description="Search query for name or SKU"
    )
    category: Optional[str] = Field(
        None, max_length=100, description="Filter by category"
    )
    min_price: Optional[float] = Field(
        None, ge=0, description="Minimum price filter"
    )
    max_price: Optional[float] = Field(
        None, ge=0, description="Maximum price filter"
    )
    min_stock: Optional[int] = Field(
        None, ge=0, description="Minimum stock quantity filter"
    )
    is_featured: Optional[bool] = Field(
        None, description="Filter by featured status"
    )
    is_active: Optional[bool] = Field(
        None, description="Filter by active status"
    )
    sort_by: Optional[str] = Field(
        None, description="Sort field (name, price, stock_quantity, created_at)"
    )
    sort_order: Optional[str] = Field(
        "asc", description="Sort order (asc or desc)"
    )
    page: int = Field(1, ge=1, description="Page number")
    size: int = Field(50, ge=1, le=1000, description="Page size")

    class Config:
        schema_extra = {
            "example": {
                "category": "Widgets",
                "min_price": 10.0,
                "max_price": 50.0,
                "is_featured": True,
                "page": 1,
                "size": 20,
            }
        }