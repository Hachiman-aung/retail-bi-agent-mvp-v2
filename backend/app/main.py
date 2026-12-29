from __future__ import annotations

import csv
import io
import logging
import uuid
from datetime import date
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .analytics import branch_performance, category_performance, dashboard_summary, data_quality, get_inventory_risks, period_payload, resolve_period, sales_trend, top_products
from .assistant import assistant_caveats, classify_with_optional_llm
from .db import Branch, Product, Sale, get_db, init_db
from .schemas import AssistantRequest, AssistantResponse, DashboardSummary, Filters


app = FastAPI(title="City Mart BI Agent API", version="0.1.0", description="Read-only analytics API over synthetic retail demo data.")
logger = logging.getLogger("retailbi")
origins = [item.strip() for item in __import__("os").getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if item.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["*"])


@app.exception_handler(ValueError)
async def value_error_handler(_, exc: ValueError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(_, exc: SQLAlchemyError):
    logger.exception("Database query failed", exc_info=exc)
    return JSONResponse(status_code=503, content={"detail": "The database query failed. Check the configured database connection and try again."})


@app.on_event("startup")
def startup() -> None:
    init_db()


def filter_params(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    branch_id: int | None = Query(default=None, ge=1),
    category: str | None = Query(default=None, min_length=1, max_length=80),
) -> Filters:
    try:
        return Filters(start_date=start_date, end_date=end_date, branch_id=branch_id, category=category)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


FiltersDependency = Annotated[Filters, Depends(filter_params)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "data_mode": "synthetic"}


@app.get("/api/v1/filters")
def filters(db: Session = Depends(get_db)) -> dict[str, list[dict[str, str | int]] | list[str]]:
    branches = db.scalars(select(Branch).order_by(Branch.name)).all()
    categories = db.scalars(select(Product.category).distinct().order_by(Product.category)).all()
    return {"branches": [{"id": branch.id, "name": branch.name, "city": branch.city} for branch in branches], "categories": list(categories)}


@app.get("/api/v1/data-quality")
def quality(db: Session = Depends(get_db)):
    return data_quality(db)


@app.get("/api/v1/dashboard/summary", response_model=DashboardSummary)
def summary(filters: FiltersDependency, db: Session = Depends(get_db)):
    return dashboard_summary(db, filters)


@app.get("/api/v1/analytics/sales-trend")
def trend(filters: FiltersDependency, interval: str = Query(default="day", pattern="^(day|week)$"), db: Session = Depends(get_db)):
    start, end = resolve_period(db, filters)
    return {"period": period_payload(start, end), "interval": interval, "data": sales_trend(db, filters, interval)}


@app.get("/api/v1/analytics/top-products")
def products(filters: FiltersDependency, limit: int = Query(default=5, ge=1, le=20), db: Session = Depends(get_db)):
    start, end = resolve_period(db, filters)
    return {"period": period_payload(start, end), "data": top_products(db, filters, limit)}


@app.get("/api/v1/analytics/branch-performance")
def branches(filters: FiltersDependency, db: Session = Depends(get_db)):
    start, end = resolve_period(db, filters)
    return {"period": period_payload(start, end), "data": branch_performance(db, filters)}


@app.get("/api/v1/analytics/category-performance")
def categories(filters: FiltersDependency, db: Session = Depends(get_db)):
    start, end = resolve_period(db, filters)
    return {"period": period_payload(start, end), "data": category_performance(db, filters)}


@app.get("/api/v1/inventory/risks")
def inventory_risks(filters: FiltersDependency, db: Session = Depends(get_db)):
    end = filters.end_date or resolve_period(db, filters)[1]
    return {"lookback_days": 30, "as_of": end.isoformat(), "data": get_inventory_risks(db, filters)}


@app.post("/api/v1/assistant/chat", response_model=AssistantResponse)
async def assistant_chat(request: AssistantRequest, db: Session = Depends(get_db)):
    filters = request.filters
    start, end = resolve_period(db, filters)
    intent = await classify_with_optional_llm(request.message)
    common = {"period": period_payload(start, end), "filters": filters.model_dump(mode="json"), "caveats": assistant_caveats(), "request_id": str(uuid.uuid4())}
    if intent.tool == "unsupported":
        return AssistantResponse(
            answer="I can answer questions about sales summaries, product rankings, branch comparisons, sales trends, category performance, inventory risk, City Mart context, and demo-data quality. I only use fixed read-only tools; I cannot execute arbitrary SQL.",
            tool_used=None,
            result=[],
            **common,
        )
    if intent.tool == "get_sales_summary":
        result = dashboard_summary(db, filters)
        answer = f"For {result['period']['start_date']} to {result['period']['end_date']}, revenue was {result['revenue']:,.0f} MMK across {result['orders']:,} orders."
    elif intent.tool == "get_top_products":
        result = top_products(db, filters, intent.limit)
        answer = f"Here are the top {len(result)} products by revenue for the selected period."
    elif intent.tool == "compare_branches":
        result = branch_performance(db, filters)
        answer = "Branch performance is ranked by the selected comparison metric; this MVP defaults to revenue."
    elif intent.tool == "get_category_performance":
        result = category_performance(db, filters)
        answer = "Category performance is ranked by revenue from the filtered transaction lines."
    elif intent.tool == "get_company_context":
        result = {"company": "City Mart Holding Co., Ltd.", "product": "City Mart BI Agent", "purpose": "Read-only retail decision support", "data_mode": "Synthetic demo data"}
        answer = "This is the City Mart BI Agent prototype for City Mart Holding Co., Ltd. It currently uses synthetic demo data, not live company systems."
    elif intent.tool == "get_data_quality":
        result = data_quality(db)
        answer = f"The demo contains {result['branches']} branches, {result['products']} products, {result['sales_lines']:,} sales lines, and {result['inventory_rows']} inventory rows."
    elif intent.tool == "get_sales_trend":
        result = sales_trend(db, filters, intent.interval)
        answer = f"The {intent.interval}-level sales trend is computed directly from filtered transaction lines."
    else:
        result = get_inventory_risks(db, filters)
        answer = f"I found {sum(row['status'] in {'REORDER_SOON', 'STOCKOUT_RISK'} for row in result)} inventory rows with reorder risk."
    return AssistantResponse(answer=answer, tool_used=intent.tool, result=result, **common)


@app.get("/api/v1/reports/sales.csv")
def sales_csv(filters: FiltersDependency, db: Session = Depends(get_db)):
    start, end = resolve_period(db, filters)
    rows = db.execute(
        select(Sale.order_id, Sale.sold_at, Branch.name, Branch.city, Product.sku, Product.name, Product.category, Sale.quantity, Sale.unit_price, Sale.discount_amount)
        .join(Branch, Branch.id == Sale.branch_id)
        .join(Product, Product.id == Sale.product_id)
        .where(*__import__("app.analytics", fromlist=["sale_conditions"]).sale_conditions(filters, start, end))
        .order_by(Sale.sold_at)
    ).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["order_id", "sold_at", "branch", "city", "sku", "product", "category", "quantity", "unit_price", "discount_amount", "revenue"])
    for row in rows:
        revenue = float(row.quantity * row.unit_price - row.discount_amount)
        writer.writerow([row.order_id, row.sold_at.isoformat(), row.name, row.city, row.sku, row[5], row.category, row.quantity, float(row.unit_price), float(row.discount_amount), round(revenue, 2)])
    output.seek(0)
    filename = f"retail-sales-{start.isoformat()}-to-{end.isoformat()}.csv"
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{filename}"'})
