from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx
from pydantic import BaseModel, Field

from .schemas import Filters


class Intent(BaseModel):
    tool: str = Field(pattern=r"^(get_sales_summary|get_top_products|compare_branches|get_sales_trend|get_inventory_risks|get_category_performance|get_company_context|get_data_quality|unsupported)$")
    limit: int = Field(default=5, ge=1, le=20)
    interval: str = Field(default="day", pattern=r"^(day|week)$")
    metric: str = Field(default="revenue", pattern=r"^(revenue|orders|units_sold)$")


ALLOWED_TOOLS = {
    "get_sales_summary",
    "get_top_products",
    "compare_branches",
    "get_sales_trend",
    "get_inventory_risks",
    "get_category_performance",
    "get_company_context",
    "get_data_quality",
}


def fallback_intent(message: str) -> Intent:
    text = message.lower()
    if any(phrase in text for phrase in ("company name", "what company", "who are you", "what is this app", "city mart", "cmhl", "brand")):
        return Intent(tool="get_company_context")
    if any(word in text for word in ("data source", "dataset", "data quality", "how many products", "how many sales", "synthetic", "demo data", "refresh")):
        return Intent(tool="get_data_quality")
    if any(word in text for word in ("inventory", "stock", "reorder", "out of stock")):
        return Intent(tool="get_inventory_risks")
    if any(phrase in text for phrase in ("by category", "category performance", "category sales", "which category", "categories")):
        return Intent(tool="get_category_performance")
    if any(word in text for word in ("trend", "over time", "daily", "weekly")):
        return Intent(tool="get_sales_trend", interval="week" if "week" in text else "day")
    if any(word in text for word in ("branch", "branches", "store comparison", "compare")):
        return Intent(tool="compare_branches", metric="units_sold" if "unit" in text else "revenue")
    if any(word in text for word in ("top", "highest", "best", "most revenue", "best-selling", "best selling", "popular", "rank")):
        match = re.search(r"\b([1-9]|1\d|20)\b", text)
        return Intent(tool="get_top_products", limit=int(match.group(1)) if match else 5)
    if any(word in text for word in ("sales", "revenue", "orders", "summary", "performance")):
        return Intent(tool="get_sales_summary")
    return Intent(tool="unsupported")


async def classify_with_optional_llm(message: str) -> Intent:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return fallback_intent(message)
    payload = {
        "model": os.getenv("LLM_MODEL", "gpt-4o-mini"),
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Classify the retail question into exactly one allowed tool. "
                    "Never generate SQL. Return JSON only with tool and optional limit, interval, metric. "
                    "Allowed tools: get_sales_summary, get_top_products, compare_branches, "
                    "get_sales_trend, get_inventory_risks, get_category_performance, "
                    "get_company_context, get_data_quality, unsupported."
                ),
            },
            {"role": "user", "content": message},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.post(
                f"{os.getenv('OPENAI_BASE_URL', 'https://api.openai.com/v1').rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            intent = Intent.model_validate(json.loads(content))
            if intent.tool not in ALLOWED_TOOLS and intent.tool != "unsupported":
                return fallback_intent(message)
            return intent
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        return fallback_intent(message)


def assistant_caveats() -> list[str]:
    return [
        "Synthetic demo data only; this is not connected to City Mart systems.",
        "The database computes the figures; the assistant only classifies and explains them.",
        "Inventory labels are simple planning rules, not a guarantee of future availability.",
        "The assistant can only call the fixed read-only tools shown in the API; it cannot execute arbitrary SQL.",
    ]
