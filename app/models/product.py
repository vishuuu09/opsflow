"""SQLAlchemy model for Product."""

from sqlalchemy import Column, Integer, String, DateTime, Boolean, Numeric, Text, Index
from sqlalchemy.sql import func
from app.core.database import Base


class Product(Base):
    """Product model representing a product entity."""

    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False, index=True)
    description = Column(Text, nullable=True)
    sku = Column(String(100), unique=True, nullable=False, index=True)
    price = Column(Numeric(10, 2), nullable=False, default=0.0)
    cost_price = Column(Numeric(10, 2), nullable=True, default=0.0)
    stock_quantity = Column(Integer, nullable=False, default=0)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    is_featured = Column(Boolean, default=False, nullable=False)
    category = Column(String(100), nullable=True)
    supplier = Column(String(200), nullable=True)
    weight = Column(String(50), nullable=True)
    dimensions = Column(String(100), nullable=True)
    product_metadata = Column(Text, nullable=True)  # JSON string for additional attributes
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Indexes for common query patterns
    __table_args__ = (
        Index("ix_products_sku", "sku", unique=True),
        Index("ix_products_active", "is_active"),
        Index("ix_products_category", "category"),
        Index("ix_products_featured", "is_featured"),
        Index("ix_products_price", "price"),
        Index("ix_products_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Product(id={self.id}, name={self.name}, sku={self.sku})>"

    @property
    def formatted_price(self) -> str:
        """Return price as formatted string."""
        return f"${self.price:.2f}"

    @property
    def is_in_stock(self) -> bool:
        """Check if product has stock."""
        return self.stock_quantity > 0

    @property
    def profit_margin(self) -> float:
        """Calculate profit margin."""
        if self.cost_price is None or self.cost_price == 0:
            return 0.0
        if self.price == 0:
            return 0.0
        return round((float(self.price) - float(self.cost_price)) / float(self.price) * 100, 2)