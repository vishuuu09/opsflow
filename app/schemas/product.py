"""Pydantic schemas for Product."""

from datetime import datetime
from typing import Optional, List, Literal
from pydantic import BaseModel, Field, model_validator


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    description: Optional[str] = None
    sku: str = Field(..., min_length=1, max_length=100)
    price: float = Field(..., gt=0)
    cost_price: Optional[float] = Field(None, ge=0)
    stock_quantity: int = Field(0, ge=0)
    is_active: bool = True
    is_featured: bool = False
    category: Optional[str] = Field(None, max_length=100)
    supplier: Optional[str] = Field(None, max_length=200)
    weight: Optional[str] = Field(None, max_length=50)
    dimensions: Optional[str] = Field(None, max_length=100)
    metadata: Optional[dict] = None

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Widget Classic", "description": "The classic widget, our best seller",
                "sku": "WIDGET-001", "price": 29.99, "cost_price": 12.50,
                "stock_quantity": 100, "is_active": True, "is_featured": True,
                "category": "Widgets", "supplier": "Acme Corp", "weight": "0.5 lb",
                "dimensions": "10x5x2 cm", "metadata": {"color": "blue", "material": "plastic"},
            }
        }


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    description: Optional[str] = None
    price: Optional[float] = Field(None, gt=0)
    cost_price: Optional[float] = Field(None, ge=0)
    stock_quantity: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None
    is_featured: Optional[bool] = None
    category: Optional[str] = Field(None, max_length=100)
    supplier: Optional[str] = Field(None, max_length=200)
    weight: Optional[str] = Field(None, max_length=50)
    dimensions: Optional[str] = Field(None, max_length=100)
    metadata: Optional[dict] = None


class ProductInDB(BaseModel):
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
    metadata: Optional[dict] = Field(default=None, validation_alias="product_metadata")
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProductResponse(BaseModel):
    product: ProductInDB


class ProductListResponse(BaseModel):
    products: List[ProductInDB]
    total: int
    page: int
    size: int
    pages: int


class ProductSearchParams(BaseModel):
    query: Optional[str] = Field(None, max_length=150)
    category: Optional[str] = Field(None, max_length=100)
    min_price: Optional[float] = Field(None, ge=0)
    max_price: Optional[float] = Field(None, ge=0)
    min_stock: Optional[int] = Field(None, ge=0)
    is_featured: Optional[bool] = None
    is_active: Optional[bool] = None
    sort_by: Optional[Literal["name", "price", "stock_quantity", "created_at"]] = None
    sort_order: Literal["asc", "desc"] = "asc"
    page: int = Field(1, ge=1)
    size: int = Field(50, ge=1, le=1000)

    @model_validator(mode="after")
    def validate_price_range(self):
        """Reject a minimum price greater than the maximum price."""
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price must be less than or equal to max_price")
        return self
