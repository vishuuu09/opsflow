"""Order Repository for OpsFlow.

Handles data access operations for Order entities.
"""

from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.customer import Customer
from app.schemas.order import (
    OrderInDB,
    OrderWithItemsInDB,
    OrderItemInDB,
)


class OrderRepository:
    """Repository for Order data access operations."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, order_data: dict) -> OrderWithItemsInDB:
        """Create a new order.

        Args:
            order_data: Dictionary with order fields including customer_id and items

        Returns:
            Created order as OrderWithItemsInDB schema

        Raises:
            ValueError: If customer or products not found, or insufficient stock
        """
        # Validate customer exists
        customer_id = order_data.get("customer_id")
        if not customer_id:
            raise ValueError("customer_id is required")

        stmt = select(Customer).where(Customer.id == customer_id)
        customer = self.db.execute(stmt).scalar_one_or_none()

        if not customer:
            raise ValueError(f"Customer with ID {customer_id} not found")

        # Process order items and calculate totals
        subtotal = 0.0
        order_items = []
        product_updates = {}  # Track product stock changes

        for item_data in order_data.get("items", []):
            product_id = item_data.get("product_id")
            quantity = item_data.get("quantity", 1)

            if not product_id:
                raise ValueError("product_id is required for each item")

            # Check product exists and has sufficient stock
            stmt = select(Product).where(Product.id == product_id)
            product = self.db.execute(stmt).scalar_one_or_none()

            if not product:
                raise ValueError(f"Product with ID {product_id} not found")

            if not product.is_active:
                raise ValueError(f"Product with ID {product_id} is not active")

            if product.stock_quantity < quantity:
                raise ValueError(
                    f"Product with ID {product_id} has insufficient stock "
                    f"(available: {product.stock_quantity}, requested: {quantity})"
                )

            # Calculate item price
            unit_price = float(product.price)
            item_total = unit_price * quantity

            # Create order item
            order_item = OrderItem(
                product_id=product_id,
                quantity=quantity,
                unit_price=unit_price,
                total_price=item_total,
            )

            # Track stock reduction
            product_updates[product_id] = product_updates.get(product_id, 0) + quantity

            subtotal += item_total
            order_items.append(order_item)

        # Calculate tax and total
        tax_rate = 0.10  # 10% tax
        tax = round(subtotal * tax_rate, 2)
        total = round(subtotal + tax, 2)

        # Generate order number
        import uuid
        from datetime import datetime

        order_number = f"ORD-{datetime.utcnow().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"

        # Create the order
        new_order = Order(
            order_number=order_number,
            customer_id=customer_id,
            status="pending",
            subtotal=subtotal,
            tax=tax,
            total=total,
            payment_status="pending",
            notes=order_data.get("notes"),
        )

        # Add items to order
        new_order.items = order_items

        self.db.add(new_order)

        # Reduce product stock
        for product_id, total_reduction in product_updates.items():
            stmt = select(Product).where(Product.id == product_id)
            product = self.db.execute(stmt).scalar_one_or_none()
            if product:
                product.stock_quantity -= total_reduction

        self.db.commit()
        self.db.refresh(new_order)

        # Refresh items with product data
        for item in new_order.items:
            self.db.refresh(item.product)

        # Return complete order with items
        return self._to_order_with_items(new_order)

    def _to_order_with_items(self, order: Order) -> OrderWithItemsInDB:
        """Convert Order model to OrderWithItemsInDB schema.

        Args:
            order: Order model instance

        Returns:
            OrderWithItemsInDB schema
        """
        # Get items for this order
        items_stmt = select(OrderItem).where(OrderItem.order_id == order.id)
        items_result = self.db.execute(items_stmt)
        items = items_result.scalars().all()

        return OrderWithItemsInDB(
            id=order.id,
            order_number=order.order_number,
            customer_id=order.customer_id,
            status=order.status,
            subtotal=float(order.subtotal) if order.subtotal else 0.0,
            tax=float(order.tax) if order.tax else 0.0,
            total=float(order.total) if order.total else 0.0,
            payment_status=order.payment_status,
            items=[
                OrderItemInDB(
                    id=item.id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                    unit_price=float(item.unit_price) if item.unit_price else 0.0,
                    total_price=float(item.total_price) if item.total_price else 0.0,
                )
                for item in items
            ],
            created_at=order.created_at,
            updated_at=order.updated_at,
        )

    def get_by_id(self, order_id: int) -> Optional[OrderWithItemsInDB]:
        """Get order by ID with items.

        Args:
            order_id: Order database ID

        Returns:
            OrderWithItemsInDB schema or None if not found
        """
        stmt = select(Order).where(Order.id == order_id)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return None

        return self._to_order_with_items(result)

    def list_all(
        self,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        customer_id: Optional[int] = None,
    ) -> tuple[list[OrderWithItemsInDB], int]:
        """List orders with pagination and filtering.

        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return
            status: Filter by order status
            customer_id: Filter by customer ID

        Returns:
            Tuple of (list of OrderWithItemsInDB, total count)
        """
        # Build query
        stmt = select(Order)
        count_stmt = select(func.count()).select_from(Order)

        if status:
            stmt = stmt.where(Order.status == status)
            count_stmt = count_stmt.where(Order.status == status)

        if customer_id is not None:
            stmt = stmt.where(Order.customer_id == customer_id)
            count_stmt = count_stmt.where(Order.customer_id == customer_id)

        # Get total count
        total = self.db.execute(count_stmt).scalar_one()

        # Apply pagination
        stmt = stmt.offset(skip).limit(limit)

        # Execute query
        results = self.db.execute(stmt).scalars().all()

        return [
            self._to_order_with_items(order) for order in results
        ], total

    def update_status(
        self,
        order_id: int,
        new_status: str,
    ) -> Optional[OrderWithItemsInDB]:
        """Update order status.

        Args:
            order_id: Order ID to update
            new_status: New status value

        Returns:
            Updated OrderWithItemsInDB schema or None if not found
        """
        stmt = select(Order).where(Order.id == order_id)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return None

        result.status = new_status
        self.db.commit()
        self.db.refresh(result)

        return self._to_order_with_items(result)

    def exists(self, order_number: str) -> bool:
        """Check if an order with given order number exists.

        Args:
            order_number: Order number to check

        Returns:
            True if exists, False otherwise
        """
        stmt = select(Order).where(Order.order_number == order_number)
        result = self.db.execute(stmt).scalar_one_or_none()
        return result is not None