"""Customer API routes for OpsFlow."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import List, Optional

from app.core.database import get_db
from app.models.customer import Customer
from app.schemas.customer import (
    CustomerCreate,
    CustomerUpdate,
    CustomerInDB,
    CustomerResponse,
    CustomerListResponse,
)


router = APIRouter(prefix="/v1/customers", tags=["Customers"])


@router.post(
    "/", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED
)
async def create_customer(
    customer_data: CustomerCreate,
    db: Session = Depends(get_db),
):
    """Create a new customer."""
    # Check if customer with same email already exists
    stmt = select(Customer).where(Customer.email == customer_data.email)
    result = db.execute(stmt)
    existing_customer = result.scalar_one_or_none()

    if existing_customer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Customer with email {customer_data.email} already exists",
        )

    # Create new customer
    from datetime import datetime, timezone

    new_customer = Customer(
        name=customer_data.name,
        email=customer_data.email,
        phone=customer_data.phone,
        address=customer_data.address,
        city=customer_data.city,
        state=customer_data.state,
        postal_code=customer_data.postal_code,
        country=customer_data.country,
        is_active=True,
    )

    db.add(new_customer)
    db.commit()
    db.refresh(new_customer)

    return CustomerResponse(customer=CustomerInDB.from_orm(new_customer))


@router.get("/", response_model=CustomerListResponse)
async def list_customers(
    page: int = 1,
    size: int = 50,
    is_active: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    """List customers with pagination and filtering."""
    from app.core.config import Settings

    settings = Settings()

    # Build query
    stmt = select(Customer)
    if is_active is not None:
        stmt = stmt.where(Customer.is_active == is_active)

    # Get total count
    count_stmt = select(func.count()).select_from(Customer)
    if is_active is not None:
        count_stmt = count_stmt.where(Customer.is_active == is_active)
    total = db.execute(count_stmt).scalar_one()

    # Apply pagination
    offset = (page - 1) * size
    stmt = stmt.offset(offset).limit(size)

    customers = db.execute(stmt).scalars().all()

    total_pages = (total + size - 1) // size if total > 0 else 0

    return CustomerListResponse(
        customers=[CustomerInDB.from_orm(c) for c in customers],
        total=total,
        page=page,
        size=size,
        pages=total_pages,
    )


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
):
    """Get a specific customer by ID."""
    stmt = select(Customer).where(Customer.id == customer_id)
    result = db.execute(stmt)
    customer = result.scalar_one_or_none()

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer with ID {customer_id} not found",
        )

    return CustomerResponse(customer=CustomerInDB.from_orm(customer))


@router.put("/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: int,
    customer_data: CustomerUpdate,
    db: Session = Depends(get_db),
):
    """Update customer information."""
    stmt = select(Customer).where(Customer.id == customer_id)
    result = db.execute(stmt)
    customer = result.scalar_one_or_none()

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer with ID {customer_id} not found",
        )

    # Update fields if provided
    update_data = customer_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(customer, field, value)

    db.commit()
    db.refresh(customer)

    return CustomerResponse(customer=CustomerInDB.from_orm(customer))


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer(
    customer_id: int,
    db: Session = Depends(get_db),
):
    """Delete a customer."""
    stmt = select(Customer).where(Customer.id == customer_id)
    result = db.execute(stmt)
    customer = result.scalar_one_or_none()

    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer with ID {customer_id} not found",
        )

    db.delete(customer)
    db.commit()

    return None