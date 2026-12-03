"""Report API routes for OpsFlow."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func, extract
from typing import List, Dict, Any

from app.core.database import get_db
from app.models.customer import Customer
from app.models.product import Product
from app.models.order import Order, OrderItem
from datetime import datetime, timedelta


router = APIRouter(prefix="/v1/reports", tags=["Reports"])


@router.get("/sales/summary", tags=["Reports"])
async def sales_summary(
    start_date: str = None,
    end_date: str = None,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Generate sales summary report."""
    # Build base queries
    order_stmt = select(Order)
    count_stmt = select(func.count()).select_from(Order)

    # Apply date filters
    if start_date:
        try:
            from datetime import datetime
            start_dt = datetime.fromisoformat(start_date)
            order_stmt = order_stmt.where(Order.created_at >= start_dt)
            count_stmt = count_stmt.where(Order.created_at >= start_dt)
        except ValueError:
            pass

    if end_date:
        try:
            from datetime import datetime
            # End date is inclusive, so add one day
            from datetime import datetime, timedelta
            end_dt = datetime.fromisoformat(end_date) + timedelta(days=1)
            order_stmt = order_stmt.where(Order.created_at <= end_dt)
            count_stmt = count_stmt.where(Order.created_at <= end_dt)
        except ValueError:
            pass

    # Get total orders
    total_orders = db.execute(count_stmt).scalar_one()

    # Get total sales
    sales_stmt = select(func.coalesce(func.sum(Order.total), 0))
    if start_date or end_date:
        if start_date:
            sales_stmt = sales_stmt.where(Order.created_at >= start_date)
        if end_date:
            from datetime import datetime, timedelta
            end_dt = datetime.fromisoformat(end_date) + timedelta(days=1)
            sales_stmt = sales_stmt.where(Order.created_at <= end_dt)

    total_sales = float(db.execute(sales_stmt).scalar_one())

    # Get average order value
    avg_stmt = select(func.coalesce(func.avg(Order.total), 0))
    if start_date or end_date:
        if start_date:
            avg_stmt = avg_stmt.where(Order.created_at >= start_date)
        if end_date:
            avg_stmt = avg_stmt.where(Order.created_at <= end_date + timedelta(days=1))

    avg_order_value = float(db.execute(avg_stmt).scalar_one())

    # Get orders by status
    status_stmt = select(Order.status, func.count(Order.id)).group_by(Order.status)
    if start_date or end_date:
        if start_date:
            status_stmt = status_stmt.where(Order.created_at >= start_date)
        if end_date:
            status_stmt = status_stmt.where(Order.created_at <= end_date + timedelta(days=1))

    status_results = db.execute(status_stmt).all()
    orders_by_status = {
        status: count for status, count in status_results
    }

    # Get monthly sales trend (last 6 months)
    monthly_stmt = (
        select(
            extract("year", Order.created_at).label("year"),
            extract("month", Order.created_at).label("month"),
            func.coalesce(func.sum(Order.total), 0).label("monthly_total"),
        )
        .group_by("year", "month")
        .order_by("year", "month")
    )
    if start_date:
        monthly_stmt = monthly_stmt.where(Order.created_at >= start_date)
    if end_date:
        monthly_stmt = monthly_stmt.where(Order.created_at <= end_date + timedelta(days=1))

    monthly_results = db.execute(monthly_stmt).all()
    monthly_sales = []
    for year, month, monthly_total in monthly_results:
        monthly_sales.append({
            "year": int(year),
            "month": int(month),
            "total": float(monthly_total),
        })

    # Get top products by order frequency
    product_stmt = (
        select(Product.name, func.count(OrderItem.id).label("order_count"))
        .select_from(Product)
        .join(OrderItem, Product.id == OrderItem.product_id)
        .join(Order, Order.id == OrderItem.order_id)
    )
    if start_date or end_date:
        if start_date:
            product_stmt = product_stmt.where(Order.created_at >= start_date)
        if end_date:
            product_stmt = product_stmt.where(Order.created_at <= end_date + timedelta(days=1))

    product_stmt = product_stmt.order_by(func.count(OrderItem.id).desc()).limit(10)
    product_results = db.execute(product_stmt).all()

    top_products = [
        {"name": name, "orders": int(count)}
        for name, count in product_results
    ]

    return {
        "total_orders": int(total_orders),
        "total_sales": round(total_sales, 2),
        "average_order_value": round(avg_order_value, 2),
        "orders_by_status": orders_by_status,
        "monthly_sales": monthly_sales,
        "top_products": top_products,
    }


@router.get("/customers/growth", tags=["Reports"])
async def customer_growth(
    start_date: str = None,
    end_date: str = None,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Generate customer growth report."""
    # Get new customers by month
    growth_stmt = (
        select(
            extract("year", Customer.created_at).label("year"),
            extract("month", Customer.created_at).label("month"),
            func.count(Customer.id).label("new_customers"),
        )
        .group_by("year", "month")
        .order_by("year", "month")
    )

    if start_date:
        from datetime import datetime
        growth_stmt = growth_stmt.where(Customer.created_at >= datetime.fromisoformat(start_date))
    if end_date:
        from datetime import datetime, timedelta
        growth_stmt = growth_stmt.where(Customer.created_at <= datetime.fromisoformat(end_date) + timedelta(days=1))

    growth_results = db.execute(growth_stmt).all()

    customer_growth = []
    for year, month, new_customers in growth_results:
        customer_growth.append({
            "year": int(year),
            "month": int(month),
            "new_customers": int(new_customers),
        })

    return {"customer_growth": customer_growth}


@router.get("/products/analytics", tags=["Reports"])
async def product_analytics(
    start_date: str = None,
    end_date: str = None,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Generate product analytics report."""
    # Get product sales summary
    product_sales_stmt = (
        select(
            Product.name,
            Product.sku,
            Product.category,
            func.count(OrderItem.id).label("units_sold"),
            func.coalesce(func.sum(OrderItem.total_price), 0).label("revenue"),
            func.coalesce(func.avg(OrderItem.total_price), 0).label("avg_order_value"),
        )
        .select_from(Product)
        .outerjoin(OrderItem, Product.id == OrderItem.product_id)
        .outerjoin(Order, Order.id == OrderItem.order_id)
    )

    if start_date or end_date:
        if start_date:
            from datetime import datetime
            product_sales_stmt = product_sales_stmt.where(Order.created_at >= datetime.fromisoformat(start_date))
        if end_date:
            from datetime import datetime, timedelta
            product_sales_stmt = product_sales_stmt.where(Order.created_at <= datetime.fromisoformat(end_date) + timedelta(days=1))

    product_sales_stmt = product_sales_stmt.group_by(Product.id, Product.name, Product.sku, Product.category)\
        .order_by(func.coalesce(func.sum(OrderItem.total_price), 0).desc())

    product_results = db.execute(product_sales_stmt).all()

    analytics = []
    for name, sku, category, units_sold, revenue, avg_ov in product_results:
        analytics.append({
            "name": name,
            "sku": sku,
            "category": category,
            "units_sold": int(units_sold) if units_sold else 0,
            "revenue": round(float(revenue), 2) if revenue else 0.0,
            "average_order_value": round(float(avg_ov), 2) if avg_ov else 0.0,
        })

    return {"product_analytics": analytics}


@router.get("/inventory/alerts", tags=["Reports"])
async def inventory_alerts(
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Generate inventory alerts for low stock items."""
    # Get products with low stock (below threshold of 10)
    low_stock_stmt = select(Product).where(
        Product.is_active == True,
        Product.stock_quantity < 10
    )
    low_stock_results = db.execute(low_stock_stmt).scalars().all()

    alerts = []
    for product in low_stock_results:
        alerts.append({
            "product_id": product.id,
            "sku": product.sku,
            "name": product.name,
            "current_stock": product.stock_quantity,
            "threshold": 10,
            "message": f"Low stock alert: {product.name} has only {product.stock_quantity} units remaining",
        })

    return {"low_stock_alerts": alerts, "total_alerts": len(alerts)}


@router.get("/orders/timeline", tags=["Reports"])
async def order_timeline(
    days: int = 30,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Generate order timeline for the last N days."""
    from datetime import datetime, timedelta

    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)

    # Get orders created each day
    timeline_stmt = (
        select(
            func.date_trunc("day", Order.created_at).label("date"),
            func.count(Order.id).label("order_count"),
            func.coalesce(func.sum(Order.total), 0).label("daily_total"),
        )
        .where(Order.created_at >= start_date)
        .group_by(func.date_trunc("day", Order.created_at))
        .order_by(func.date_trunc("day", Order.created_at))
    )

    timeline_results = db.execute(timeline_stmt).all()

    timeline = []
    for date, order_count, daily_total in timeline_results:
        timeline.append({
            "date": date.isoformat() if hasattr(date, 'isoformat') else str(date),
            "order_count": int(order_count) if order_count else 0,
            "daily_total": round(float(daily_total), 2) if daily_total else 0.0,
        })

    return {"timeline": timeline, "period_days": days}