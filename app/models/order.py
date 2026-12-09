"""SQLAlchemy models for Order and OrderItem."""

from sqlalchemy import Column, Integer, String, DateTime, Numeric, ForeignKey, Index, Text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class Order(Base):
    """Order model representing a customer order."""

    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)
    status = Column(String(50), nullable=False, default="pending", index=True)
    subtotal = Column(Numeric(10, 2), nullable=False, default=0.0)
    tax = Column(Numeric(10, 2), nullable=False, default=0.0)
    total = Column(Numeric(10, 2), nullable=False, default=0.0)
    shipping_address = Column(Text, nullable=True)
    shipping_city = Column(String(100), nullable=True)
    shipping_state = Column(String(100), nullable=True)
    shipping_postal_code = Column(String(20), nullable=True)
    shipping_country = Column(String(100), nullable=True)
    payment_method = Column(String(50), nullable=True)
    payment_status = Column(String(50), nullable=False, default="pending")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    customer = relationship("Customer", backref="orders")
    items = relationship("OrderItem", backref="order", cascade="all, delete-orphan")

    # Indexes on id, order_number, customer_id and status are generated
    # from their Column declarations. Keep only additional query indexes.
    __table_args__ = (
        Index("ix_orders_created", "created_at"),
        Index("ix_orders_payment", "payment_status"),
        # Match common order-list filters with chronological sorting.
        Index("ix_orders_customer_created", "customer_id", "created_at"),
        Index("ix_orders_status_created", "status", "created_at"),
        # Supports total-range filters and total-based sorting.
        Index("ix_orders_total", "total"),
    )

    def __repr__(self) -> str:
        return f"<Order(id={self.id}, order_number={self.order_number}, customer_id={self.customer_id})>"

    @property
    def formatted_total(self) -> str:
        return f"${self.total:.2f}"

    @property
    def formatted_subtotal(self) -> str:
        return f"${self.subtotal:.2f}"

    @property
    def item_count(self) -> int:
        return len(self.items) if self.items else 0


class OrderItem(Base):
    """Order item model representing an item within an order."""

    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Numeric(10, 2), nullable=False)
    total_price = Column(Numeric(10, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Column-level indexes on id, order_id and product_id are automatic.

    def __repr__(self) -> str:
        return f"<OrderItem(id={self.id}, order_id={self.order_id}, product_id={self.product_id}, qty={self.quantity})>"

    @property
    def formatted_unit_price(self) -> str:
        return f"${self.unit_price:.2f}"

    @property
    def formatted_total_price(self) -> str:
        return f"${self.total_price:.2f}"
