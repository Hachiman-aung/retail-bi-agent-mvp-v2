from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class Filters(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    branch_id: int | None = Field(default=None, ge=1)
    category: str | None = Field(default=None, min_length=1, max_length=80)

    @field_validator("end_date")
    @classmethod
    def end_date_not_before_start(cls, value: date, info):
        start = info.data.get("start_date")
        if start and value < start:
            raise ValueError("end_date must be on or after start_date")
        return value


class DashboardSummary(BaseModel):
    currency: str = "MMK"
    revenue: float
    orders: int
    units_sold: int
    gross_profit: float | None
    average_basket_value: float | None
    products_at_reorder_risk: int
    period: dict[str, str]
    previous_period: dict[str, str]
    revenue_change_pct: float | None
    orders_change_pct: float | None
    units_change_pct: float | None
    data_mode: Literal["synthetic", "licensed_sample"] = "synthetic"


class TrendPoint(BaseModel):
    date: str
    revenue: float
    units_sold: int


class TopProduct(BaseModel):
    product_id: int
    sku: str
    product: str
    category: str
    revenue: float
    units_sold: int


class BranchPerformance(BaseModel):
    branch_id: int
    branch: str
    city: str
    revenue: float
    orders: int
    units_sold: int


class InventoryRisk(BaseModel):
    sku: str
    product: str
    category: str
    branch: str
    current_stock: int
    average_daily_units_sold: float
    lead_time_days: int
    reorder_point: float
    days_of_cover: float | None
    status: Literal["OK", "REORDER_SOON", "STOCKOUT_RISK", "INSUFFICIENT_DATA"]
    reason: str


class AssistantRequest(BaseModel):
    message: str = Field(min_length=3, max_length=500)
    filters: Filters = Filters()


class AssistantResponse(BaseModel):
    answer: str
    tool_used: str | None
    result: list[dict[str, Any]] | dict[str, Any]
    period: dict[str, str]
    filters: dict[str, Any]
    caveats: list[str]
    request_id: str
