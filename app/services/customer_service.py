"""Customer Service for OpsFlow.

Business logic layer for customer operations.
"""

from typing import Optional, List, Dict, Any
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories.customer_repository import CustomerRepository
from app.processing.validator import DataValidator
from app.processing.duplicate_detector import DuplicateDetector


class CustomerService:
    """Service layer for customer business logic."""

    def __init__(self, db: Session):
        self.repository = CustomerRepository(db)
        self.validator = DataValidator()
        self.detector = DuplicateDetector()

    def create_customer(self, customer_data: dict) -> Dict[str, Any]:
        """Create a new customer with validation.

        Args:
            customer_data: Dictionary with customer fields

        Returns:
            Dictionary with creation result

        Raises:
            HTTPException: If validation fails or customer already exists
        """
        # Validate customer data
        validation_result = self.validator.validate_customer_data(
            name=customer_data.get("name", ""),
            email=customer_data.get("email", ""),
            phone=customer_data.get("phone"),
        )

        if not validation_result.is_valid:
            raise HTTPException(
                status_code=400,
                detail={
                    "errors": validation_result.to_dict()["errors"],
                    "message": "Customer validation failed",
                },
            )

        # Check for duplicates
        existing = self.repository.get_by_email(customer_data["email"])
        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"Customer with email {customer_data['email']} already exists",
            )

        # Create customer
        created = self.repository.create(customer_data)

        return {
            "status": "success",
            "customer": created,
            "message": "Customer created successfully",
        }

    def get_customer(self, customer_id: int) -> Dict[str, Any]:
        """Get customer by ID.

        Args:
            customer_id: Customer database ID

        Returns:
            Dictionary with customer data or 404 error
        """
        customer = self.repository.get_by_id(customer_id)

        if not customer:
            raise HTTPException(
                status_code=404,
                detail=f"Customer with ID {customer_id} not found",
            )

        return {
            "status": "success",
            "customer": customer,
        }

    def list_customers(
        self,
        page: int = 1,
        size: int = 50,
        is_active: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """List customers with pagination.

        Args:
            page: Page number (1-indexed)
            size: Page size
            is_active: Filter by active status

        Returns:
            Dictionary with paginated customer list
        """
        customers, total = self.repository.list_all(
            skip=(page - 1) * size,
            limit=size,
            is_active=is_active,
        )

        total_pages = (total + size - 1) // size if total > 0 else 0

        return {
            "status": "success",
            "customers": customers,
            "pagination": {
                "page": page,
                "size": size,
                "total": total,
                "pages": total_pages,
            },
        }

    def update_customer(
        self,
        customer_id: int,
        update_data: dict,
    ) -> Dict[str, Any]:
        """Update customer information.

        Args:
            customer_id: Customer ID to update
            update_data: Dictionary of fields to update

        Returns:
            Dictionary with update result

        Raises:
            HTTPException: If customer not found or validation fails
        """
        # Check if customer exists
        existing = self.repository.get_by_id(customer_id)
        if not existing:
            raise HTTPException(
                status_code=404,
                detail=f"Customer with ID {customer_id} not found",
            )

        # Validate if name or email being updated
        if "name" in update_data or "email" in update_data:
            name = update_data.get("name", existing.get("name", ""))
            email = update_data.get("email", existing.get("email", ""))

            validation_result = self.validator.validate_customer_data(
                name=name,
                email=email,
            )

            if not validation_result.is_valid:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "errors": validation_result.to_dict()["errors"],
                        "message": "Customer validation failed",
                    },
                )

        # Update customer
        updated = self.repository.update(customer_id, update_data)

        return {
            "status": "success",
            "customer": updated,
            "message": "Customer updated successfully",
        }

    def delete_customer(self, customer_id: int) -> Dict[str, Any]:
        """Delete a customer.

        Args:
            customer_id: Customer ID to delete

        Returns:
            Dictionary with deletion result

        Raises:
            HTTPException: If customer not found or has associated orders
        """
        # Check if customer exists
        existing = self.repository.get_by_id(customer_id)
        if not existing:
            raise HTTPException(
                status_code=404,
                detail=f"Customer with ID {customer_id} not found",
            )

        # Check for associated orders (soft delete approach - set inactive)
        # In a full implementation, you might want to check for orders and
        # either cascade delete or raise an error

        # For now, we'll soft delete by setting is_active to False
        self.repository.update(customer_id, {"is_active": False})

        return {
            "status": "success",
            "message": f"Customer {existing['name']} deactivated successfully",
        }

    def check_duplicate_emails(
        self, emails: List[str]
    ) -> Dict[str, Any]:
        """Check for duplicate emails in a list.

        Args:
            emails: List of email addresses to check

        Returns:
            Dictionary with duplicate information
        """
        # Get existing customers with these emails
        existing_emails = []
        for email in emails:
            existing = self.repository.get_by_email(email)
            if existing:
                existing_emails.append(
                    {"email": email, "customer_id": existing["id"], "name": existing["name"]}
                )

        # Also check within the provided list for duplicates
        seen = {}
        list_duplicates = []
        for email in emails:
            normalized = email.lower().strip()
            if normalized in seen:
                list_duplicates.append(
                    {"email": email, "duplicate_of": seen[normalized], "message": "Duplicate email in list"}
                )
            else:
                seen[normalized] = email

        return {
            "status": "success",
            "existing_emails": existing_emails,
            "list_duplicates": list_duplicates,
            "total_checked": len(emails),
        }