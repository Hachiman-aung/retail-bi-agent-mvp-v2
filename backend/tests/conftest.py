from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base, Branch, Inventory, Product, Sale, get_db
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([
            Branch(id=1, name="Test Central", city="Test City"),
            Branch(id=2, name="Test North", city="Test City"),
            Product(id=1, sku="SKU-001", name="Test Rice", category="Pantry", unit_cost=Decimal("500"), unit_price=Decimal("800")),
            Product(id=2, sku="SKU-002", name="Test Tea", category="Beverages", unit_cost=Decimal("300"), unit_price=Decimal("600")),
        ])
        session.add_all([
            Sale(id=1, order_id="ORD-1", sold_at=datetime(2026, 1, 1, 10), branch_id=1, product_id=1, quantity=4, unit_price=Decimal("800"), discount_amount=Decimal("0")),
            Sale(id=2, order_id="ORD-2", sold_at=datetime(2026, 1, 2, 11), branch_id=1, product_id=2, quantity=2, unit_price=Decimal("600"), discount_amount=Decimal("0")),
            Sale(id=3, order_id="ORD-3", sold_at=datetime(2026, 1, 2, 12), branch_id=2, product_id=1, quantity=1, unit_price=Decimal("800"), discount_amount=Decimal("100")),
        ])
        session.add_all([
            Inventory(id=1, branch_id=1, product_id=1, stock_on_hand=0, lead_time_days=3, safety_stock_units=2),
            Inventory(id=2, branch_id=1, product_id=2, stock_on_hand=100, lead_time_days=3, safety_stock_units=2),
            Inventory(id=3, branch_id=2, product_id=1, stock_on_hand=50, lead_time_days=3, safety_stock_units=2),
        ])
        session.commit()

    def override_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()
