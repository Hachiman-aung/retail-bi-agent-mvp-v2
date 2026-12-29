from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .db import Branch, Inventory, Product, Sale
from .schemas import Filters


LOOKBACK_DAYS = 30


def money(value: Any) -> float:
    return round(float(value or 0), 2)


def resolve_period(db: Session, filters: Filters) -> tuple[date, date]:
    latest = db.scalar(select(func.max(Sale.sold_at)))
    earliest = db.scalar(select(func.min(Sale.sold_at)))
    fallback_end = (latest.date() if latest else date.today())
    fallback_start = (earliest.date() if earliest else fallback_end - timedelta(days=30))
    start = filters.start_date or fallback_start
    end = filters.end_date or fallback_end
    if end < start:
        raise ValueError("end_date must be on or after start_date")
    return start, end


def sale_conditions(filters: Filters, start: date, end: date):
    conditions = [Sale.sold_at >= datetime.combine(start, time.min), Sale.sold_at < datetime.combine(end + timedelta(days=1), time.min)]
    if filters.branch_id is not None:
        conditions.append(Sale.branch_id == filters.branch_id)
    if filters.category:
        conditions.append(Product.category == filters.category)
    return conditions


def period_payload(start: date, end: date) -> dict[str, str]:
    return {"start_date": start.isoformat(), "end_date": end.isoformat()}


def previous_period(start: date, end: date) -> tuple[date, date]:
    days = (end - start).days + 1
    previous_end = start - timedelta(days=1)
    return previous_end - timedelta(days=days - 1), previous_end


def period_metrics(db: Session, filters: Filters, start: date, end: date) -> dict[str, Any]:
    rows = db.execute(
        select(Sale.quantity, Sale.unit_price, Sale.discount_amount, Product.unit_cost, Sale.order_id)
        .join(Product, Product.id == Sale.product_id)
        .where(*sale_conditions(filters, start, end))
    ).all()
    revenue = sum((Decimal(row.quantity) * row.unit_price - row.discount_amount) for row in rows)
    cost = sum((Decimal(row.quantity) * row.unit_cost) for row in rows)
    orders = len({row.order_id for row in rows})
    return {
        "revenue": money(revenue),
        "orders": orders,
        "units_sold": sum(row.quantity for row in rows),
        "gross_profit": money(revenue - cost) if rows else None,
        "average_basket_value": money(revenue / orders) if orders else None,
    }


def percent_change(current: float | None, previous: float | None) -> float | None:
    if previous in (None, 0) or current is None:
        return None
    return round(((current - previous) / previous) * 100, 1)


def dashboard_summary(db: Session, filters: Filters) -> dict[str, Any]:
    start, end = resolve_period(db, filters)
    current = period_metrics(db, filters, start, end)
    previous_start, previous_end = previous_period(start, end)
    previous = period_metrics(db, filters, previous_start, previous_end)
    risks = get_inventory_risks(db, Filters(branch_id=filters.branch_id, category=filters.category))
    at_risk = sum(item["status"] in {"REORDER_SOON", "STOCKOUT_RISK"} for item in risks)
    return {
        "currency": "MMK",
        **current,
        "products_at_reorder_risk": at_risk,
        "period": period_payload(start, end),
        "previous_period": period_payload(previous_start, previous_end),
        "revenue_change_pct": percent_change(current["revenue"], previous["revenue"]),
        "orders_change_pct": percent_change(current["orders"], previous["orders"]),
        "units_change_pct": percent_change(current["units_sold"], previous["units_sold"]),
        "data_mode": "synthetic",
    }


def sales_trend(db: Session, filters: Filters, interval: str = "day") -> list[dict[str, Any]]:
    start, end = resolve_period(db, filters)
    rows = db.execute(
        select(Sale.sold_at, Sale.quantity, Sale.unit_price, Sale.discount_amount)
        .join(Product, Product.id == Sale.product_id)
        .where(*sale_conditions(filters, start, end))
    ).all()
    totals: dict[str, dict[str, Any]] = defaultdict(lambda: {"revenue": Decimal("0"), "units_sold": 0})
    for row in rows:
        bucket = row.sold_at.date()
        if interval == "week":
            bucket -= timedelta(days=bucket.weekday())
        key = bucket.isoformat()
        totals[key]["revenue"] += Decimal(row.quantity) * row.unit_price - row.discount_amount
        totals[key]["units_sold"] += row.quantity
    return [{"date": key, "revenue": money(value["revenue"]), "units_sold": value["units_sold"]} for key, value in sorted(totals.items())]


def top_products(db: Session, filters: Filters, limit: int = 5) -> list[dict[str, Any]]:
    start, end = resolve_period(db, filters)
    revenue_expr = func.sum(Sale.quantity * Sale.unit_price - Sale.discount_amount)
    rows = db.execute(
        select(Product.id, Product.sku, Product.name, Product.category, revenue_expr.label("revenue"), func.sum(Sale.quantity).label("units_sold"))
        .join(Sale, Sale.product_id == Product.id)
        .where(*sale_conditions(filters, start, end))
        .group_by(Product.id, Product.sku, Product.name, Product.category)
        .order_by(revenue_expr.desc())
        .limit(limit)
    ).all()
    return [
        {"product_id": row.id, "sku": row.sku, "product": row.name, "category": row.category, "revenue": money(row.revenue), "units_sold": int(row.units_sold)}
        for row in rows
    ]


def branch_performance(db: Session, filters: Filters) -> list[dict[str, Any]]:
    start, end = resolve_period(db, filters)
    revenue_expr = func.sum(Sale.quantity * Sale.unit_price - Sale.discount_amount)
    rows = db.execute(
        select(Branch.id, Branch.name, Branch.city, revenue_expr.label("revenue"), func.count(func.distinct(Sale.order_id)).label("orders"), func.sum(Sale.quantity).label("units_sold"))
        .join(Sale, Sale.branch_id == Branch.id)
        .join(Product, Product.id == Sale.product_id)
        .where(*sale_conditions(filters, start, end))
        .group_by(Branch.id, Branch.name, Branch.city)
        .order_by(revenue_expr.desc())
    ).all()
    return [
        {"branch_id": row.id, "branch": row.name, "city": row.city, "revenue": money(row.revenue), "orders": int(row.orders), "units_sold": int(row.units_sold)}
        for row in rows
    ]


def category_performance(db: Session, filters: Filters) -> list[dict[str, Any]]:
    start, end = resolve_period(db, filters)
    revenue_expr = func.sum(Sale.quantity * Sale.unit_price - Sale.discount_amount)
    rows = db.execute(
        select(Product.category, revenue_expr.label("revenue"), func.count(func.distinct(Sale.order_id)).label("orders"), func.sum(Sale.quantity).label("units_sold"))
        .join(Sale, Sale.product_id == Product.id)
        .where(*sale_conditions(filters, start, end))
        .group_by(Product.category)
        .order_by(revenue_expr.desc())
    ).all()
    return [
        {"category": row.category, "revenue": money(row.revenue), "orders": int(row.orders), "units_sold": int(row.units_sold)}
        for row in rows
    ]


def data_quality(db: Session) -> dict[str, Any]:
    latest = db.scalar(select(func.max(Sale.sold_at)))
    earliest = db.scalar(select(func.min(Sale.sold_at)))
    return {
        "mode": "synthetic",
        "source": "deterministic seed generator",
        "branches": db.scalar(select(func.count(Branch.id))) or 0,
        "products": db.scalar(select(func.count(Product.id))) or 0,
        "sales_lines": db.scalar(select(func.count(Sale.id))) or 0,
        "inventory_rows": db.scalar(select(func.count(Inventory.id))) or 0,
        "period": period_payload(earliest.date(), latest.date()) if earliest and latest else None,
        "limitations": ["Not connected to City Mart operational systems.", "Synthetic values require business validation before operational use."],
    }


def get_inventory_risks(db: Session, filters: Filters) -> list[dict[str, Any]]:
    latest = db.scalar(select(func.max(Sale.sold_at)))
    end = filters.end_date or (latest.date() if latest else date.today())
    start = end - timedelta(days=LOOKBACK_DAYS - 1)
    conditions = [Sale.sold_at >= datetime.combine(start, time.min), Sale.sold_at < datetime.combine(end + timedelta(days=1), time.min)]
    if filters.branch_id is not None:
        conditions.append(Sale.branch_id == filters.branch_id)
    if filters.category:
        conditions.append(Product.category == filters.category)
    sales = db.execute(
        select(Sale.branch_id, Sale.product_id, Sale.quantity)
        .join(Product, Product.id == Sale.product_id)
        .where(*conditions)
    ).all()
    units: dict[tuple[int, int], int] = defaultdict(int)
    for row in sales:
        units[(row.branch_id, row.product_id)] += row.quantity
    inventory_query = select(Inventory, Branch.name, Product.sku, Product.name, Product.category).join(Branch).join(Product)
    if filters.branch_id is not None:
        inventory_query = inventory_query.where(Inventory.branch_id == filters.branch_id)
    if filters.category:
        inventory_query = inventory_query.where(Product.category == filters.category)
    rows = db.execute(inventory_query).all()
    output: list[dict[str, Any]] = []
    for inventory, branch_name, sku, product_name, category in rows:
        avg_daily = units[(inventory.branch_id, inventory.product_id)] / LOOKBACK_DAYS
        reorder_point = avg_daily * inventory.lead_time_days + inventory.safety_stock_units
        if avg_daily <= 0:
            status = "INSUFFICIENT_DATA"
            reason = "No sales in the 30-day lookback window; risk is not inferred."
            cover = None
        else:
            cover = inventory.stock_on_hand / avg_daily
            if inventory.stock_on_hand <= avg_daily * inventory.lead_time_days:
                status = "STOCKOUT_RISK"
                reason = "Current stock is at or below expected demand during supplier lead time."
            elif inventory.stock_on_hand <= reorder_point:
                status = "REORDER_SOON"
                reason = "Current stock is at or below lead-time demand plus safety stock."
            else:
                status = "OK"
                reason = "Current stock is above the configured reorder point."
        output.append(
            {
                "sku": sku,
                "product": product_name,
                "category": category,
                "branch": branch_name,
                "current_stock": inventory.stock_on_hand,
                "average_daily_units_sold": round(avg_daily, 2),
                "lead_time_days": inventory.lead_time_days,
                "reorder_point": round(reorder_point, 2),
                "days_of_cover": round(cover, 2) if cover is not None else None,
                "status": status,
                "reason": reason,
            }
        )
    order = {"STOCKOUT_RISK": 0, "REORDER_SOON": 1, "INSUFFICIENT_DATA": 2, "OK": 3}
    return sorted(output, key=lambda item: (order[item["status"]], -item["average_daily_units_sold"]))
