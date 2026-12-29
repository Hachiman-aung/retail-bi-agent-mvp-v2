from app.seed import make_seed_data


def test_seed_data_uses_stable_explicit_ids():
    branches, products, sales, inventory = make_seed_data()
    assert [row["id"] for row in branches] == list(range(1, 6))
    assert [row["id"] for row in products] == list(range(1, 121))
    assert sales[0]["branch_id"] == branches[0]["id"]
    assert sales[0]["product_id"] in {row["id"] for row in products}
    assert inventory[0]["id"] == 1


def test_dashboard_summary_uses_filtered_data(client):
    response = client.get("/api/v1/dashboard/summary", params={"start_date": "2026-01-01", "end_date": "2026-01-02", "branch_id": 1})
    assert response.status_code == 200
    body = response.json()
    assert body["revenue"] == 4400.0
    assert body["orders"] == 2
    assert body["units_sold"] == 6
    assert body["average_basket_value"] == 2200.0
    assert body["previous_period"]["end_date"] == "2025-12-31"
    assert body["data_mode"] == "synthetic"


def test_top_products_limit_and_order(client):
    response = client.get("/api/v1/analytics/top-products", params={"start_date": "2026-01-01", "end_date": "2026-01-02", "limit": 1})
    assert response.status_code == 200
    assert response.json()["data"][0]["sku"] == "SKU-001"
    assert client.get("/api/v1/analytics/top-products", params={"limit": 0}).status_code == 422


def test_inventory_explains_stockout_and_insufficient_data(client):
    response = client.get("/api/v1/inventory/risks", params={"end_date": "2026-01-02"})
    assert response.status_code == 200
    rows = {row["sku"] + row["branch"]: row for row in response.json()["data"]}
    assert rows["SKU-001Test Central"]["status"] == "STOCKOUT_RISK"
    assert "lead time" in rows["SKU-001Test Central"]["reason"]


def test_csv_export_and_unsupported_question(client):
    csv_response = client.get("/api/v1/reports/sales.csv", params={"start_date": "2026-01-01", "end_date": "2026-01-02"})
    assert csv_response.status_code == 200
    assert "order_id" in csv_response.text
    chat = client.post("/api/v1/assistant/chat", json={"message": "What is the weather today?", "filters": {}})
    assert chat.status_code == 200
    assert chat.json()["tool_used"] is None


def test_reversed_dashboard_dates_return_validation_error(client):
    response = client.get("/api/v1/dashboard/summary", params={"start_date": "2026-01-02", "end_date": "2026-01-01"})
    assert response.status_code == 422
    assert "end_date" in response.json()["detail"]


def test_assistant_supports_context_and_category_questions(client):
    company = client.post("/api/v1/assistant/chat", json={"message": "What is the company name?", "filters": {}})
    assert company.status_code == 200
    assert company.json()["tool_used"] == "get_company_context"
    assert "City Mart" in company.json()["answer"]
    categories = client.post("/api/v1/assistant/chat", json={"message": "Which categories generated the most revenue?", "filters": {}})
    assert categories.status_code == 200
    assert categories.json()["tool_used"] == "get_category_performance"


def test_v2_category_and_data_quality_endpoints(client):
    categories = client.get("/api/v1/analytics/category-performance", params={"start_date": "2026-01-01", "end_date": "2026-01-02"})
    assert categories.status_code == 200
    assert categories.json()["data"]
    quality = client.get("/api/v1/data-quality")
    assert quality.status_code == 200
    assert quality.json()["mode"] == "synthetic"
