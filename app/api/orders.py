"""Order API routes for OpsFlow."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func, update

from app.core.database import get_db
from app.core.security import authorize_api_request
from app.models.customer import Customer
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.schemas.order import (
    OrderCreate,
    OrderUpdate,
    OrderInDB,
    OrderWithItemsInDB,
    OrderListResponse,
    OrderSearchParams,
    OrderItemCreate,
    OrderItemInDB,
    OrderItemResponse,
)


router = APIRouter(prefix="/v1/orders", tags=["Orders"], dependencies=[Depends(authorize_api_request)])


def _locked_products_statement(product_ids):
    """Lock inventory rows in a stable order to reduce concurrent overselling."""
    return (
        select(Product)
        .where(Product.id.in_(product_ids))
        .order_by(Product.id)
        .with_for_update()
    )


def _decrement_inventory(db: Session, requested_quantities: dict) -> None:
    """Atomically decrement stock only when enough inventory remains."""
    for product_id, quantity in sorted(requested_quantities.items()):
        result = db.execute(
            update(Product)
            .where(
                Product.id == product_id,
                Product.is_active.is_(True),
                Product.stock_quantity >= quantity,
            )
            .values(stock_quantity=Product.stock_quantity - quantity)
        )

        if result.rowcount == 1:
            continue

        # The stock or product state changed after it was initially read.
        current_product = db.execute(
            select(Product).where(Product.id == product_id)
        ).scalar_one_or_none()
        if current_product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found",
            )
        if not current_product.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product with ID {product_id} is not active",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Product with ID {product_id} has insufficient stock "
                f"(available: {current_product.stock_quantity}, "
                f"requested: {quantity})"
            ),
        )


@router.post(
    "/", response_model=OrderWithItemsInDB, status_code=status.HTTP_201_CREATED
)
async def create_order(
    order_data: OrderCreate,
    db: Session = Depends(get_db),
):
    """Create a new order."""
    # Validate customer exists
    customer_stmt = select(Customer).where(Customer.id == order_data.customer_id)
    customer = db.execute(customer_stmt).scalar_one_or_none()

    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer with ID {order_data.customer_id} not found",
        )

    # Aggregate quantities before checking stock. A product can appear on
    # multiple order lines, so checking each line independently can oversell.
    requested_quantities = {}
    for item_data in order_data.items:
        requested_quantities[item_data.product_id] = (
            requested_quantities.get(item_data.product_id, 0) + item_data.quantity
        )

    products = db.execute(
        _locked_products_statement(requested_quantities)
    ).scalars().all()
    products_by_id = {product.id: product for product in products}

    # Validate every requested product before changing any inventory.
    for product_id, requested_quantity in requested_quantities.items():
        product = products_by_id.get(product_id)
        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found",
            )

        if not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product with ID {product_id} is not active",
            )

        if product.stock_quantity < requested_quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Product with ID {product_id} has insufficient stock "
                    f"(available: {product.stock_quantity}, "
                    f"requested: {requested_quantity})"
                ),
            )

    # Preserve individual order lines and their prices.
    subtotal = 0.0
    order_items = []
    for item_data in order_data.items:
        product = products_by_id[item_data.product_id]
        unit_price = float(product.price)
        item_total = unit_price * item_data.quantity
        subtotal += item_total
        order_items.append(
            OrderItem(
                product_id=item_data.product_id,
                quantity=item_data.quantity,
                unit_price=unit_price,
                total_price=item_total,
            )
        )

    # Use a conditional UPDATE so stock cannot go negative even if another
    # transaction changes inventory after the initial validation query.
    _decrement_inventory(db, requested_quantities)

    # Calculate tax (simple 10% tax for now)
    tax_rate = 0.10
    tax = round(subtotal * tax_rate, 2)
    total = round(subtotal + tax, 2)

    # Generate order number
    from uuid import uuid4
    from datetime import datetime, timezone

    order_number = f"ORD-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{str(uuid4())[:8].upper()}"

    # Create the order
    new_order = Order(
        order_number=order_number,
        customer_id=order_data.customer_id,
        status="pending",
        subtotal=subtotal,
        tax=tax,
        total=total,
        shipping_address=order_data.shipping_address,
        shipping_city=order_data.shipping_city,
        shipping_state=order_data.shipping_state,
        shipping_postal_code=order_data.shipping_postal_code,
        shipping_country=order_data.shipping_country,
        payment_status="pending",
        notes=order_data.notes,
    )

    new_order.items = order_items
    db.add(new_order)
    db.commit()
    db.refresh(new_order)

    return OrderWithItemsInDB.model_validate(new_order)

@router.get("/", response_model=OrderListResponse)
async def list_orders(
    search: OrderSearchParams = Depends(),
    db: Session = Depends(get_db),
):
    """List orders with pagination, filtering, and sorting."""
    # Reject contradictory ranges instead of silently returning misleading results.
    if (
        search.min_total is not None
        and search.max_total is not None
        and search.min_total > search.max_total
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_total must be less than or equal to max_total",
        )

    if (
        search.start_date is not None
        and search.end_date is not None
        and search.start_date > search.end_date
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date must be earlier than or equal to end_date",
        )

    # Build query
    stmt = select(Order)
    count_stmt = select(func.count()).select_from(Order)

    # Apply filters
    if search.query:
        search_like = f"%{search.query}%"
        stmt = stmt.where(Order.order_number.ilike(search_like))
        count_stmt = count_stmt.where(Order.order_number.ilike(search_like))

    if search.customer_id is not None:
        stmt = stmt.where(Order.customer_id == search.customer_id)
        count_stmt = count_stmt.where(Order.customer_id == search.customer_id)

    if search.status:
        stmt = stmt.where(Order.status == search.status)
        count_stmt = count_stmt.where(Order.status == search.status)

    if search.min_total is not None:
        stmt = stmt.where(Order.total >= search.min_total)
        count_stmt = count_stmt.where(Order.total >= search.min_total)

    if search.max_total is not None:
        stmt = stmt.where(Order.total <= search.max_total)
        count_stmt = count_stmt.where(Order.total <= search.max_total)

    if search.start_date is not None:
        stmt = stmt.where(Order.created_at >= search.start_date)
        count_stmt = count_stmt.where(Order.created_at >= search.start_date)

    if search.end_date is not None:
        stmt = stmt.where(Order.created_at <= search.end_date)
        count_stmt = count_stmt.where(Order.created_at <= search.end_date)

    # Apply sorting
    sort_field = search.sort_by or "created_at"
    sort_order = search.sort_order or "desc"

    if sort_field == "order_number":
        if sort_order == "desc":
            stmt = stmt.order_by(Order.order_number.desc())
        else:
            stmt = stmt.order_by(Order.order_number.asc())
    elif sort_field == "total":
        if sort_order == "desc":
            stmt = stmt.order_by(Order.total.desc())
        else:
            stmt = stmt.order_by(Order.total.asc())
    elif sort_field == "created_at":
        if sort_order == "desc":
            stmt = stmt.order_by(Order.created_at.desc())
        else:
            stmt = stmt.order_by(Order.created_at.asc())

    # Apply pagination
    count = db.execute(count_stmt).scalar_one()
    offset = (search.page - 1) * search.size
    stmt = stmt.offset(offset).limit(search.size)

    orders = db.execute(stmt).scalars().all()

    # The list response contains order summaries, not line items. Avoid
    # issuing one unused order_items query for every order on the page.
    orders_with_items = [
        OrderInDB(
            id=order.id,
            order_number=order.order_number,
            customer_id=order.customer_id,
            status=order.status,
            subtotal=float(order.subtotal) if order.subtotal else 0.0,
            tax=float(order.tax) if order.tax else 0.0,
            total=float(order.total) if order.total else 0.0,
            payment_status=order.payment_status,
            created_at=order.created_at,
            updated_at=order.updated_at,
        )
        for order in orders
    ]

    total_pages = (count + search.size - 1) // search.size if count > 0 else 0

    return OrderListResponse(
        orders=orders_with_items,
        total=count,
        page=search.page,
        size=search.size,
        pages=total_pages,
    )


@router.get("/{order_id}", response_model=OrderWithItemsInDB)
async def get_order(
    order_id: int,
    db: Session = Depends(get_db),
):
    """Get a specific order by ID."""
    stmt = select(Order).where(Order.id == order_id)
    result = db.execute(stmt)
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} not found",
        )

    # Get items for this order
    items_stmt = select(OrderItem).where(OrderItem.order_id == order.id)
    items_result = db.execute(items_stmt)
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
            {
                "id": item.id,
                "product_id": item.product_id,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price) if item.unit_price else 0.0,
                "total_price": float(item.total_price) if item.total_price else 0.0,
            }
            for item in items
        ],
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


@router.put("/{order_id}", response_model=OrderWithItemsInDB)
async def update_order(
    order_id: int,
    order_data: OrderUpdate,
    db: Session = Depends(get_db),
):
    """Update order information."""
    stmt = select(Order).where(Order.id == order_id)
    result = db.execute(stmt)
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} not found",
        )

    # Update fields if provided
    update_data = order_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(order, field, value)

    db.commit()
    db.refresh(order)

    return OrderWithItemsInDB.model_validate(order)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_order(
    order_id: int,
    db: Session = Depends(get_db),
):
    """Delete an order."""
    stmt = select(Order).where(Order.id == order_id)
    result = db.execute(stmt)
    order = result.scalar_one_or_none()

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} not found",
        )

    db.delete(order)
    db.commit()

    return None