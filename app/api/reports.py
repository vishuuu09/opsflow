"""Report API routes for OpsFlow."""

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, extract, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import authorize_api_request
from app.models.customer import Customer
from app.models.order import Order, OrderItem
from app.models.product import Product


router = APIRouter(prefix="/v1/reports", tags=["Reports"], dependencies=[Depends(authorize_api_request)])


def _date_conditions(column, start_date: date | None, end_date: date | None):
    """Build consistent inclusive date filters using a half-open datetime range."""
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date must be earlier than or equal to end_date",
        )

    conditions = []
    if start_date:
        conditions.append(column >= datetime.combine(start_date, time.min))
    if end_date:
        conditions.append(column < datetime.combine(end_date + timedelta(days=1), time.min))
    return conditions


@router.get("/sales/summary")
async def sales_summary(
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate sales metrics for an optional inclusive date range."""
    conditions = _date_conditions(Order.created_at, start_date, end_date)

    total_orders = db.execute(
        select(func.count()).select_from(Order).where(*conditions)
    ).scalar_one()

    total_sales = db.execute(
        select(func.coalesce(func.sum(Order.total), 0)).where(*conditions)
    ).scalar_one()

    average_order_value = db.execute(
        select(func.coalesce(func.avg(Order.total), 0)).where(*conditions)
    ).scalar_one()

    status_results = db.execute(
        select(Order.status, func.count(Order.id))
        .where(*conditions)
        .group_by(Order.status)
    ).all()

    monthly_results = db.execute(
        select(
            extract("year", Order.created_at).label("year"),
            extract("month", Order.created_at).label("month"),
            func.coalesce(func.sum(Order.total), 0).label("monthly_total"),
        )
        .where(*conditions)
        .group_by("year", "month")
        .order_by("year", "month")
    ).all()

    product_results = db.execute(
        select(
            Product.name,
            func.count(func.distinct(Order.id)).label("order_count"),
        )
        .select_from(Product)
        .join(OrderItem, Product.id == OrderItem.product_id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(*conditions)
        .group_by(Product.id, Product.name)
        .order_by(func.count(func.distinct(Order.id)).desc())
        .limit(10)
    ).all()

    return {
        "total_orders": int(total_orders),
        "total_sales": round(float(total_sales), 2),
        "average_order_value": round(float(average_order_value), 2),
        "orders_by_status": {
            order_status: int(count) for order_status, count in status_results
        },
        "monthly_sales": [
            {
                "year": int(year),
                "month": int(month),
                "total": round(float(monthly_total), 2),
            }
            for year, month, monthly_total in monthly_results
        ],
        "top_products": [
            {"name": name, "orders": int(order_count)}
            for name, order_count in product_results
        ],
    }


@router.get("/customers/growth")
async def customer_growth(
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate monthly customer growth for an optional inclusive date range."""
    conditions = _date_conditions(Customer.created_at, start_date, end_date)
    results = db.execute(
        select(
            extract("year", Customer.created_at).label("year"),
            extract("month", Customer.created_at).label("month"),
            func.count(Customer.id).label("new_customers"),
        )
        .where(*conditions)
        .group_by("year", "month")
        .order_by("year", "month")
    ).all()

    return {
        "customer_growth": [
            {
                "year": int(year),
                "month": int(month),
                "new_customers": int(count),
            }
            for year, month, count in results
        ]
    }


@router.get("/products/analytics")
async def product_analytics(
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate product sales analytics for an optional inclusive date range."""
    conditions = _date_conditions(Order.created_at, start_date, end_date)
    stmt = (
        select(
            Product.name,
            Product.sku,
            Product.category,
            func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
            func.coalesce(func.sum(OrderItem.total_price), 0).label("revenue"),
            func.coalesce(func.avg(OrderItem.total_price), 0).label("average_order_value"),
        )
        .select_from(Product)
        .outerjoin(OrderItem, Product.id == OrderItem.product_id)
        .outerjoin(Order, Order.id == OrderItem.order_id)
        .group_by(Product.id, Product.name, Product.sku, Product.category)
        .order_by(func.coalesce(func.sum(OrderItem.total_price), 0).desc())
    )
    if conditions:
        stmt = stmt.where(*conditions)

    results = db.execute(stmt).all()
    return {
        "product_analytics": [
            {
                "name": name,
                "sku": sku,
                "category": category,
                "units_sold": int(units_sold),
                "revenue": round(float(revenue), 2),
                "average_order_value": round(float(avg_value), 2),
            }
            for name, sku, category, units_sold, revenue, avg_value in results
        ]
    }


@router.get("/inventory/alerts")
async def inventory_alerts(
    threshold: int = Query(default=10, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return active products with stock below the requested threshold."""
    products = db.execute(
        select(Product).where(
            Product.is_active.is_(True),
            Product.stock_quantity < threshold,
        )
    ).scalars().all()

    alerts = [
        {
            "product_id": product.id,
            "sku": product.sku,
            "name": product.name,
            "current_stock": product.stock_quantity,
            "threshold": threshold,
            "message": (
                f"Low stock alert: {product.name} has only "
                f"{product.stock_quantity} units remaining"
            ),
        }
        for product in products
    ]
    return {"low_stock_alerts": alerts, "total_alerts": len(alerts)}


@router.get("/orders/timeline")
async def order_timeline(
    days: int = Query(default=30, ge=1, le=3650),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate daily order counts and sales totals for the last N days."""
    end_date = datetime.now(timezone.utc)
    start_date = end_date - timedelta(days=days)

    results = db.execute(
        select(
            func.date(Order.created_at).label("date"),
            func.count(Order.id).label("order_count"),
            func.coalesce(func.sum(Order.total), 0).label("daily_total"),
        )
        .where(Order.created_at >= start_date)
        .group_by(func.date(Order.created_at))
        .order_by(func.date(Order.created_at))
    ).all()

    return {
        "timeline": [
            {
                "date": str(day),
                "order_count": int(order_count),
                "daily_total": round(float(daily_total), 2),
            }
            for day, order_count, daily_total in results
        ],
        "period_days": days,
    }
