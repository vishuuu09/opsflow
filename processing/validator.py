"""Data Validator module for OpsFlow.

Handles validation of customer, product, and order data,
identifying incorrect or invalid records.
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

from app.models.customer import Customer
from app.models.product import Product
from app.models.order import Order


class ValidationError:
    """Represents a single validation error."""

    def __init__(self, field: str, message: str, value: Any = None,
                 record_id: Optional[int] = None):
        self.field = field
        self.message = message
        self.value = value
        self.record_id = record_id

    def __repr__(self) -> str:
        return f"ValidationError(field='{self.field}', message='{self.message}', record_id={self.record_id})"


class ValidationResult:
    """Result of validating a record."""

    def __init__(self):
        self.is_valid: bool = True
        self.errors: List[ValidationError] = []
        self.warnings: List[ValidationError] = []

    def add_error(self, field: str, message: str, value: Any = None,
                  record_id: Optional[int] = None) -> None:
        """Add a validation error."""
        self.is_valid = False
        self.errors.append(ValidationError(field, message, value, record_id))

    def add_warning(self, field: str, message: str, value: Any = None,
                    record_id: Optional[int] = None) -> None:
        """Add a validation warning."""
        self.warnings.append(ValidationError(field, message, value, record_id))

    def has_errors(self) -> bool:
        """Check if there are any validation errors."""
        return len(self.errors) > 0

    def has_warnings(self) -> bool:
        """Check if there are any validation warnings."""
        return len(self.warnings) > 0

    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return {
            "is_valid": self.is_valid,
            "errors": [{"field": e.field, "message": e.message, "value": e.value}
                       for e in self.errors],
            "warnings": [{"field": e.field, "message": e.message, "value": e.value}
                         for e in self.warnings],
        }


class DataValidator:
    """Validator for customer, product, and order data."""

    @staticmethod
    def validate_customer_data(name: str, email: str,
                               phone: Optional[str] = None,
                               **kwargs) -> ValidationResult:
        """Validate customer data.

        Args:
            name: Customer name
            email: Customer email
            phone: Customer phone (optional)
            **kwargs: Additional fields (address, city, etc.)

        Returns:
            ValidationResult with validation status and any errors
        """
        result = ValidationResult()

        # Validate name
        if not name or not name.strip():
            result.add_error("name", "Customer name is required")
        elif len(name) < 2:
            result.add_error("name", "Customer name must be at least 2 characters")
        elif len(name) > 100:
            result.add_error("name", "Customer name must not exceed 100 characters")

        # Validate email
        if not email or not email.strip():
            result.add_error("email", "Customer email is required")
        else:
            email = email.strip()
            if '@' not in email:
                result.add_error("email", "Customer email must contain '@'")
            elif '.' not in email.split('@')[1]:
                result.add_error("email", "Customer email must contain a valid domain")

        # Validate phone (if provided)
        if phone and phone.strip():
            phone = phone.strip()
            if len(phone) < 5:
                result.add_warning("phone", "Phone number seems too short")

        return result

    @staticmethod
    def validate_product_data(name: str, sku: str, price: float,
                              cost_price: float = 0.0,
                              stock_quantity: int = 0,
                              **kwargs) -> ValidationResult:
        """Validate product data.

        Args:
            name: Product name
            sku: Product SKU
            price: Product price
            cost_price: Product cost price
            stock_quantity: Product stock quantity
            **kwargs: Additional fields

        Returns:
            ValidationResult with validation status and any errors
        """
        result = ValidationResult()

        # Validate name
        if not name or not name.strip():
            result.add_error("name", "Product name is required")
        elif len(name) < 2:
            result.add_error("name", "Product name must be at least 2 characters")
        elif len(name) > 150:
            result.add_error("name", "Product name must not exceed 150 characters")

        # Validate SKU
        if not sku or not sku.strip():
            result.add_error("sku", "Product SKU is required")
        elif len(sku) < 3:
            result.add_error("sku", "Product SKU must be at least 3 characters")
        elif len(sku) > 100:
            result.add_error("sku", "Product SKU must not exceed 100 characters")

        # Validate price
        if price is None:
            result.add_error("price", "Product price is required")
        elif price < 0:
            result.add_error("price", "Product price must be non-negative")
        elif price == 0:
            result.add_warning("price", "Product price is 0, this may indicate a free product or data error")

        # Validate cost price
        if cost_price < 0:
            result.add_error("cost_price", "Cost price must be non-negative")
        elif cost_price > price and price > 0:
            result.add_warning("cost_price", "Cost price exceeds selling price")

        # Validate stock quantity
        if stock_quantity < 0:
            result.add_error("stock_quantity", "Stock quantity must be non-negative")
        elif stock_quantity == 0:
            result.add_warning("stock_quantity", "Product has zero stock")

        return result

    @staticmethod
    def validate_order_data(customer_id: int, items: List[dict],
                            **kwargs) -> ValidationResult:
        """Validate order data.

        Args:
            customer_id: Customer ID
            items: List of order items (product_id, quantity)
            **kwargs: Additional fields

        Returns:
            ValidationResult with validation status and any errors
        """
        result = ValidationResult()

        # Validate customer_id
        if customer_id is None or customer_id <= 0:
            result.add_error("customer_id", "Valid customer ID is required")

        # Validate items
        if not items or len(items) == 0:
            result.add_error("items", "Order must have at least one item")
        else:
            for i, item in enumerate(items):
                product_id = item.get('product_id')
                quantity = item.get('quantity')

                if product_id is None:
                    result.add_error(f"items[{i}].product_id",
                                     "Product ID is required for each item")
                elif product_id <= 0:
                    result.add_error(f"items[{i}].product_id",
                                     "Product ID must be a positive integer")

                if quantity is None:
                    result.add_error(f"items[{i}].quantity",
                                     "Quantity is required for each item")
                elif quantity < 1:
                    result.add_error(f"items[{i}].quantity",
                                     "Quantity must be at least 1")
                elif quantity > 1000:
                    result.add_warning(f"items[{i}].quantity",
                                       f"Quantity {quantity} is very high, "
                                       f"verify this is correct")

        return result

    @staticmethod
    def validate_record_integrity(model_name: str, record_id: int,
                                  db_session) -> ValidationResult:
        """Validate that a database record exists and is valid.

        Args:
            model_name: Name of the model ('customer', 'product', 'order')
            record_id: ID of the record to validate
            db_session: Database session

        Returns:
            ValidationResult with validation status
        """
        result = ValidationResult()

        from sqlalchemy import select
        from app.models.customer import Customer
        from app.models.product import Product
        from app.models.order import Order

        model_map = {
            'customer': Customer,
            'product': Product,
            'order': Order,
        }

        if model_name not in model_map:
            result.add_error("model_name", f"Unknown model: {model_name}")
            return result

        model_class = model_map[model_name]

        stmt = select(model_class).where(model_class.id == record_id)
        db_record = db_session.execute(stmt).scalar_one_or_none()

        if not db_record:
            result.add_error("record_id", f"{model_name.title()} with ID {record_id} not found")
        elif not db_record.is_active:
            result.add_warning("is_active", f"{model_name.title()} with ID {record_id} is inactive")

        return result

    @staticmethod
    def validate_duplicate_check(records: List[Any],
                                 field_name: str,
                                 id_attr: str = 'id') -> ValidationResult:
        """Check for duplicate records based on a specific field.

        Args:
            records: List of model records to check
            field_name: Field name to check for duplicates
            id_attr: Attribute name for the ID

        Returns:
            ValidationResult with any duplicate information
        """
        result = ValidationResult()

        field_values = {}
        for record in records:
            field_value = getattr(record, field_name, None)
            if field_value is not None:
                if field_value in field_values:
                    # Duplicate found
                    existing_record = field_values[field_value]
                    result.add_warning(
                        "duplicate",
                        f"Duplicate {field_name} found: '{field_value}' "
                        f"already exists on record ID {getattr(existing_record, id_attr, 'unknown')}"
                    )
                else:
                    field_values[field_value] = record

        return result