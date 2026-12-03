"""SQLAlchemy model for Customer."""

from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, Index
from sqlalchemy.sql import func
from app.core.database import Base


class Customer(Base):
    """Customer model representing a customer entity."""

    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    phone = Column(String(50), nullable=True, index=True)
    address = Column(Text, nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    postal_code = Column(String(20), nullable=True)
    country = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Indexes for common query patterns
    __table_args__ = (
        Index("ix_customers_email", "email", unique=True),
        Index("ix_customers_active", "is_active"),
        Index("ix_customers_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Customer(id={self.id}, name={self.name}, email={self.email})>"

    @property
    def full_name(self) -> str:
        """Return the customer's full name."""
        return self.name

    @property
    def contact_info(self) -> dict:
        """Return contact information as a dictionary."""
        return {
            "email": self.email,
            "phone": self.phone,
            "address": self.address,
        }