"""Pydantic schemas for Customer."""

from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr


class CustomerCreate(BaseModel):
    """Schema for creating a new customer."""

    name: str = Field(..., min_length=1, max_length=100, description="Customer full name")
    email: EmailStr = Field(..., description="Customer email address (must be valid email)")
    phone: Optional[str] = Field(
        None, max_length=50, description="Customer phone number"
    )
    address: Optional[str] = Field(
        None, description="Customer street address"
    )
    city: Optional[str] = Field(None, max_length=100, description="Customer city")
    state: Optional[str] = Field(
        None, max_length=100, description="Customer state or province"
    )
    postal_code: Optional[str] = Field(
        None, max_length=20, description="Customer postal code"
    )
    country: Optional[str] = Field(
        None, max_length=100, description="Customer country"
    )

    class Config:
        schema_extra = {
            "example": {
                "name": "John Doe",
                "email": "john.doe@example.com",
                "phone": "+1-555-0123",
                "address": "123 Main St",
                "city": "Springfield",
                "state": "IL",
                "postal_code": "62701",
                "country": "USA",
            }
        }


class CustomerUpdate(BaseModel):
    """Schema for updating customer information."""

    name: Optional[str] = Field(
        None, min_length=1, max_length=100, description="Customer full name"
    )
    phone: Optional[str] = Field(
        None, max_length=50, description="Customer phone number"
    )
    address: Optional[str] = Field(
        None, description="Customer street address"
    )
    city: Optional[str] = Field(
        None, max_length=100, description="Customer city"
    )
    state: Optional[str] = Field(
        None, max_length=100, description="Customer state or province"
    )
    postal_code: Optional[str] = Field(
        None, max_length=20, description="Customer postal code"
    )
    country: Optional[str] = Field(
        None, max_length=100, description="Customer country"
    )
    is_active: Optional[bool] = Field(None, description="Customer active status")

    class Config:
        schema_extra = {
            "example": {
                "name": "John Doe Updated",
                "is_active": True,
            }
        }


class CustomerInDB(BaseModel):
    """Schema for customer database representation."""

    id: int
    name: str
    email: str
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None
    is_active: bool
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True

    @classmethod
    def from_orm(cls, obj):
        """Convert SQLAlchemy model to Pydantic model, converting datetimes to strings."""
        return cls(
            id=obj.id,
            name=obj.name,
            email=obj.email,
            phone=obj.phone,
            address=obj.address,
            city=obj.city,
            state=obj.state,
            postal_code=obj.postal_code,
            country=obj.country,
            is_active=obj.is_active,
            created_at=obj.created_at.isoformat() if obj.created_at else "",
            updated_at=obj.updated_at.isoformat() if obj.updated_at else "",
        )


class CustomerResponse(BaseModel):
    """Schema for customer API response."""

    customer: CustomerInDB

    class Config:
        schema_extra = {
            "example": {
                "customer": {
                    "id": 1,
                    "name": "John Doe",
                    "email": "john.doe@example.com",
                    "phone": "+1-555-0123",
                    "address": "123 Main St",
                    "city": "Springfield",
                    "state": "IL",
                    "postal_code": "62701",
                    "country": "USA",
                    "is_active": True,
                    "created_at": "2024-01-01T00:00:00",
                    "updated_at": "2024-01-01T00:00:00",
                }
            }
        }


class CustomerListResponse(BaseModel):
    """Schema for paginated customer list response."""

    customers: List[CustomerInDB]
    total: int
    page: int
    size: int
    pages: int

    class Config:
        schema_extra = {
            "example": {
                "customers": [
                    {
                        "id": 1,
                        "name": "John Doe",
                        "email": "john.doe@example.com",
                        "is_active": True,
                    }
                ],
                "total": 1,
                "page": 1,
                "size": 50,
                "pages": 1,
            }
        }