"""Product API routes for OpsFlow."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import List

from app.core.database import get_db
from app.models.product import Product
from app.schemas.product import (
    ProductCreate,
    ProductUpdate,
    ProductInDB,
    ProductResponse,
    ProductListResponse,
    ProductSearchParams,
)


router = APIRouter(prefix="/v1/products", tags=["Products"])


@router.post(
    "/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED
)
async def create_product(
    product_data: ProductCreate,
    db: Session = Depends(get_db),
):
    """Create a new product."""
    # Check if product with same SKU already exists
    stmt = select(Product).where(Product.sku == product_data.sku)
    result = db.execute(stmt)
    existing_product = result.scalar_one_or_none()

    if existing_product:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Product with SKU {product_data.sku} already exists",
        )

    # Create new product
    new_product = Product(
        name=product_data.name,
        description=product_data.description,
        sku=product_data.sku,
        price=product_data.price,
        cost_price=product_data.cost_price,
        stock_quantity=product_data.stock_quantity,
        is_active=product_data.is_active,
        is_featured=product_data.is_featured,
        category=product_data.category,
        supplier=product_data.supplier,
        weight=product_data.weight,
        dimensions=product_data.dimensions,
        metadata=product_data.metadata,
    )

    db.add(new_product)
    db.commit()
    db.refresh(new_product)

    return ProductResponse(product=ProductInDB.from_orm(new_product))


@router.get("/", response_model=ProductListResponse)
async def list_products(
    search: ProductSearchParams = Depends(),
    db: Session = Depends(get_db),
):
    """List products with pagination, filtering, and sorting."""
    # Build query
    stmt = select(Product)
    count_stmt = select(func.count()).select_from(Product)

    # Apply filters
    if search.query:
        search_like = f"%{search.query}%"
        stmt = stmt.where(
            (Product.name.ilike(search_like))
            | (Product.sku.ilike(search_like))
        )
        count_stmt = count_stmt.where(
            (Product.name.ilike(search_like))
            | (Product.sku.ilike(search_like))
        )

    if search.category:
        stmt = stmt.where(Product.category == search.category)
        count_stmt = count_stmt.where(Product.category == search.category)

    if search.min_price is not None:
        stmt = stmt.where(Product.price >= search.min_price)
        count_stmt = count_stmt.where(Product.price >= search.min_price)

    if search.max_price is not None:
        stmt = stmt.where(Product.price <= search.max_price)
        count_stmt = count_stmt.where(Product.price <= search.max_price)

    if search.min_stock is not None:
        stmt = stmt.where(Product.stock_quantity >= search.min_stock)
        count_stmt = count_stmt.where(Product.stock_quantity >= search.min_stock)

    if search.is_featured is not None:
        stmt = stmt.where(Product.is_featured == search.is_featured)
        count_stmt = count_stmt.where(Product.is_featured == search.is_featured)

    if search.is_active is not None:
        stmt = stmt.where(Product.is_active == search.is_active)
        count_stmt = count_stmt.where(Product.is_active == search.is_active)

    # Apply sorting
    sort_field = search.sort_by or "name"
    sort_order = search.sort_order or "asc"

    if sort_field == "name":
        if sort_order == "desc":
            stmt = stmt.order_by(Product.name.desc())
        else:
            stmt = stmt.order_by(Product.name.asc())
    elif sort_field == "price":
        if sort_order == "desc":
            stmt = stmt.order_by(Product.price.desc())
        else:
            stmt = stmt.order_by(Product.price.asc())
    elif sort_field == "stock_quantity":
        if sort_order == "desc":
            stmt = stmt.order_by(Product.stock_quantity.desc())
        else:
            stmt = stmt.order_by(Product.stock_quantity.asc())
    elif sort_field == "created_at":
        if sort_order == "desc":
            stmt = stmt.order_by(Product.created_at.desc())
        else:
            stmt = stmt.order_by(Product.created_at.asc())

    # Apply pagination
    count = db.execute(count_stmt).scalar_one()
    offset = (search.page - 1) * search.size
    stmt = stmt.offset(offset).limit(search.size)

    products = db.execute(stmt).scalars().all()

    total_pages = (count + search.size - 1) // search.size if count > 0 else 0

    return ProductListResponse(
        products=[ProductInDB.from_orm(p) for p in products],
        total=count,
        page=search.page,
        size=search.size,
        pages=total_pages,
    )


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: int,
    db: Session = Depends(get_db),
):
    """Get a specific product by ID."""
    stmt = select(Product).where(Product.id == product_id)
    result = db.execute(stmt)
    product = result.scalar_one_or_none()

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found",
        )

    return ProductResponse(product=ProductInDB.from_orm(product))


@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: int,
    product_data: ProductUpdate,
    db: Session = Depends(get_db),
):
    """Update product information."""
    stmt = select(Product).where(Product.id == product_id)
    result = db.execute(stmt)
    product = result.scalar_one_or_none()

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found",
        )

    # Update fields if provided
    update_data = product_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(product, field, value)

    db.commit()
    db.refresh(product)

    return ProductResponse(product=ProductInDB.from_orm(product))


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
):
    """Delete a product."""
    stmt = select(Product).where(Product.id == product_id)
    result = db.execute(stmt)
    product = result.scalar_one_or_none()

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found",
        )

    db.delete(product)
    db.commit()

    return None