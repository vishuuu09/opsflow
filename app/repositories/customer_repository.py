"""Customer Repository for OpsFlow.

Handles data access operations for Customer entities.
"""

from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.models.customer import Customer
from app.schemas.customer import CustomerInDB


class CustomerRepository:
    """Repository for Customer data access operations."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, customer_data: dict) -> CustomerInDB:
        """Create a new customer.

        Args:
            customer_data: Dictionary with customer fields

        Returns:
            Created customer as CustomerInDB schema

        Raises:
            ValueError: If customer with same email already exists
        """
        # Check if customer with same email already exists
        stmt = select(Customer).where(Customer.email == customer_data["email"])
        existing = self.db.execute(stmt).scalar_one_or_none()

        if existing:
            raise ValueError(f"Customer with email {customer_data['email']} already exists")

        # Create new customer
        new_customer = Customer(
            name=customer_data["name"],
            email=customer_data["email"],
            phone=customer_data.get("phone"),
            address=customer_data.get("address"),
            city=customer_data.get("city"),
            state=customer_data.get("state"),
            postal_code=customer_data.get("postal_code"),
            country=customer_data.get("country"),
            is_active=customer_data.get("is_active", True),
        )

        self.db.add(new_customer)
        self.db.commit()
        self.db.refresh(new_customer)

        return CustomerInDB.from_orm(new_customer)

    def get_by_id(self, customer_id: int) -> Optional[CustomerInDB]:
        """Get customer by ID.

        Args:
            customer_id: Customer database ID

        Returns:
            CustomerInDB schema or None if not found
        """
        stmt = select(Customer).where(Customer.id == customer_id)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return None

        return CustomerInDB.from_orm(result)

    def get_by_email(self, email: str) -> Optional[CustomerInDB]:
        """Get customer by email.

        Args:
            email: Customer email address

        Returns:
            CustomerInDB schema or None if not found
        """
        stmt = select(Customer).where(Customer.email == email)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return None

        return CustomerInDB.from_orm(result)

    def list_all(
        self,
        skip: int = 0,
        limit: int = 100,
        is_active: Optional[bool] = None,
    ) -> tuple[list[CustomerInDB], int]:
        """List customers with pagination.

        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return
            is_active: Filter by active status

        Returns:
            Tuple of (list of CustomerInDB, total count)
        """
        # Build query
        stmt = select(Customer)
        count_stmt = select(func.count()).select_from(Customer)

        if is_active is not None:
            stmt = stmt.where(Customer.is_active == is_active)
            count_stmt = count_stmt.where(Customer.is_active == is_active)

        # Get total count
        total = self.db.execute(count_stmt).scalar_one()

        # Apply pagination
        stmt = stmt.offset(skip).limit(limit)

        # Execute query
        results = self.db.execute(stmt).scalars().all()

        return [
            CustomerInDB.from_orm(customer) for customer in results
        ], total

    def update(self, customer_id: int, update_data: dict) -> Optional[CustomerInDB]:
        """Update customer information.

        Args:
            customer_id: Customer ID to update
            update_data: Dictionary of fields to update

        Returns:
            Updated CustomerInDB schema or None if not found
        """
        stmt = select(Customer).where(Customer.id == customer_id)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return None

        # Update fields
        for field, value in update_data.items():
            if hasattr(result, field):
                setattr(result, field, value)

        self.db.commit()
        self.db.refresh(result)

        return CustomerInDB.from_orm(result)

    def delete(self, customer_id: int) -> bool:
        """Delete a customer.

        Args:
            customer_id: Customer ID to delete

        Returns:
            True if deleted, False if not found
        """
        stmt = select(Customer).where(Customer.id == customer_id)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return False

        self.db.delete(result)
        self.db.commit()

        return True

    def exists(self, email: str) -> bool:
        """Check if a customer with given email exists.

        Args:
            email: Email address to check

        Returns:
            True if exists, False otherwise
        """
        stmt = select(Customer).where(Customer.email == email)
        result = self.db.execute(stmt).scalar_one_or_none()
        return result is not None