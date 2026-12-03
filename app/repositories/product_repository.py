"""Product Repository for OpsFlow.

Handles data access operations for Product entities.
"""

from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.models.product import Product
from app.schemas.product import ProductInDB


class ProductRepository:
    """Repository for Product data access operations."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, product_data: dict) -> ProductInDB:
        """Create a new product.

        Args:
            product_data: Dictionary with product fields

        Returns:
            Created product as ProductInDB schema

        Raises:
            ValueError: If product with same SKU already exists
        """
        # Check if product with same SKU already exists
        stmt = select(Product).where(Product.sku == product_data["sku"])
        existing = self.db.execute(stmt).scalar_one_or_none()

        if existing:
            raise ValueError(f"Product with SKU {product_data['sku']} already exists")

        # Create new product
        new_product = Product(
            name=product_data["name"],
            description=product_data.get("description"),
            sku=product_data["sku"],
            price=product_data["price"],
            cost_price=product_data.get("cost_price", 0.0),
            stock_quantity=product_data.get("stock_quantity", 0),
            is_active=product_data.get("is_active", True),
            is_featured=product_data.get("is_featured", False),
            category=product_data.get("category"),
            supplier=product_data.get("supplier"),
            weight=product_data.get("weight"),
            dimensions=product_data.get("dimensions"),
            metadata=product_data.get("metadata"),
        )

        self.db.add(new_product)
        self.db.commit()
        self.db.refresh(new_product)

        return ProductInDB.from_orm(new_product)

    def get_by_id(self, product_id: int) -> Optional[ProductInDB]:
        """Get product by ID.

        Args:
            product_id: Product database ID

        Returns:
            ProductInDB schema or None if not found
        """
        stmt = select(Product).where(Product.id == product_id)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return None

        return ProductInDB.from_orm(result)

    def get_by_sku(self, sku: str) -> Optional[ProductInDB]:
        """Get product by SKU.

        Args:
            sku: Product stock keeping unit

        Returns:
            ProductInDB schema or None if not found
        """
        stmt = select(Product).where(Product.sku == sku)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return None

        return ProductInDB.from_orm(result)

    def list_all(
        self,
        skip: int = 0,
        limit: int = 100,
        is_active: Optional[bool] = None,
    ) -> tuple[list[ProductInDB], int]:
        """List products with pagination.

        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return
            is_active: Filter by active status

        Returns:
            Tuple of (list of ProductInDB, total count)
        """
        # Build query
        stmt = select(Product)
        count_stmt = select(func.count()).select_from(Product)

        if is_active is not None:
            stmt = stmt.where(Product.is_active == is_active)
            count_stmt = count_stmt.where(Product.is_active == is_active)

        # Get total count
        total = self.db.execute(count_stmt).scalar_one()

        # Apply pagination
        stmt = stmt.offset(skip).limit(limit)

        # Execute query
        results = self.db.execute(stmt).scalars().all()

        return [
            ProductInDB.from_orm(product) for product in results
        ], total

    def update(self, product_id: int, update_data: dict) -> Optional[ProductInDB]:
        """Update product information.

        Args:
            product_id: Product ID to update
            update_data: Dictionary of fields to update

        Returns:
            Updated ProductInDB schema or None if not found
        """
        stmt = select(Product).where(Product.id == product_id)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return None

        # Update fields
        for field, value in update_data.items():
            if hasattr(result, field):
                setattr(result, field, value)

        self.db.commit()
        self.db.refresh(result)

        return ProductInDB.from_orm(result)

    def delete(self, product_id: int) -> bool:
        """Delete a product.

        Args:
            product_id: Product ID to delete

        Returns:
            True if deleted, False if not found
        """
        stmt = select(Product).where(Product.id == product_id)
        result = self.db.execute(stmt).scalar_one_or_none()

        if not result:
            return False

        self.db.delete(result)
        self.db.commit()

        return True

    def exists(self, sku: str) -> bool:
        """Check if a product with given SKU exists.

        Args:
            sku: Product SKU to check

        Returns:
            True if exists, False otherwise
        """
        stmt = select(Product).where(Product.sku == sku)
        result = self.db.execute(stmt).scalar_one_or_none()
        return result is not None

    def search(
        self,
        query: Optional[str] = None,
        category: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_stock: Optional[int] = None,
        is_featured: Optional[bool] = None,
        is_active: Optional[bool] = None,
    ) -> tuple[list[ProductInDB], int]:
        """Search products with filtering.

        Args:
            query: Search term for name or SKU
            category: Filter by category
            min_price: Minimum price filter
            max_price: Maximum price filter
            min_stock: Minimum stock quantity filter
            is_featured: Filter by featured status
            is_active: Filter by active status

        Returns:
            Tuple of (list of ProductInDB, total count)
        """
        # Build query
        stmt = select(Product)
        count_stmt = select(func.count()).select_from(Product)

        if query:
            search_like = f"%{query}%"
            stmt = stmt.where(
                (Product.name.ilike(search_like))
                | (Product.sku.ilike(search_like))
            )
            count_stmt = count_stmt.where(
                (Product.name.ilike(search_like))
                | (Product.sku.ilike(search_like))
            )

        if category:
            stmt = stmt.where(Product.category == category)
            count_stmt = count_stmt.where(Product.category == category)

        if min_price is not None:
            stmt = stmt.where(Product.price >= min_price)
            count_stmt = count_stmt.where(Product.price >= min_price)

        if max_price is not None:
            stmt = stmt.where(Product.price <= max_price)
            count_stmt = count_stmt.where(Product.price <= max_price)

        if min_stock is not None:
            stmt = stmt.where(Product.stock_quantity >= min_stock)
            count_stmt = count_stmt.where(Product.stock_quantity >= min_stock)

        if is_featured is not None:
            stmt = stmt.where(Product.is_featured == is_featured)
            count_stmt = count_stmt.where(Product.is_featured == is_featured)

        if is_active is not None:
            stmt = stmt.where(Product.is_active == is_active)
            count_stmt = count_stmt.where(Product.is_active == is_active)

        # Get total count
        total = self.db.execute(count_stmt).scalar_one()

        # Execute query
        results = self.db.execute(stmt).scalars().all()

        return [
            ProductInDB.from_orm(product) for product in results
        ], total