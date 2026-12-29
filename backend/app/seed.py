from __future__ import annotations

import os
import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from .db import Base, Branch, Inventory, Product, Sale, make_engine


CATEGORIES = ["Fresh Food", "Pantry", "Beverages", "Household", "Personal Care", "Snacks"]
ADJECTIVES = ["Daily", "Bright", "Harvest", "Golden", "Simple", "Good", "Urban", "Green", "Family", "Prime"]
NOUNS = ["Rice", "Tea", "Noodles", "Soap", "Juice", "Coffee", "Biscuits", "Oil", "Tissue", "Shampoo", "Sauce", "Cereal"]
BRANCHES = [("Downtown Market", "Yangon"), ("Riverside Market", "Mandalay"), ("North Point Market", "Naypyidaw"), ("Lakeview Market", "Taunggyi"), ("East Gate Market", "Bago")]


def make_seed_data(seed: int = 42):
    rng = random.Random(seed)
    products: list[dict] = []
    for idx in range(120):
        category = CATEGORIES[idx % len(CATEGORIES)]
        cost = Decimal(str(round(rng.uniform(350, 18000), 2)))
        price = (cost * Decimal(str(rng.uniform(1.18, 1.62)))).quantize(Decimal("0.01"))
        products.append({"id": idx + 1, "sku": f"SKU-{idx + 1:04d}", "name": f"{ADJECTIVES[idx % len(ADJECTIVES)]} {NOUNS[idx % len(NOUNS)]} {idx + 1:02d}", "category": category, "unit_cost": cost, "unit_price": price})
    branches = [{"id": idx + 1, "name": name, "city": city} for idx, (name, city) in enumerate(BRANCHES)]
    start = date(2025, 10, 1)
    end = date(2026, 9, 30)
    sales: list[dict] = []
    for day_offset in range((end - start).days + 1):
        current = start + timedelta(days=day_offset)
        seasonal = 1.0 + 0.18 * ((current.month % 4) / 3)
        for branch_id in range(1, len(branches) + 1):
            chosen = rng.sample(range(len(products)), 18)
            for product_index in chosen:
                product = products[product_index]
                quantity = max(1, int(rng.expovariate(1 / (2.3 * seasonal))))
                if rng.random() < 0.035:
                    quantity += rng.randint(4, 16)
                discount = (product["unit_price"] * Decimal(str(rng.choice([0, 0, 0, 0.03, 0.05, 0.1])))).quantize(Decimal("0.01"))
                sold_at = datetime.combine(current, time(hour=rng.randint(8, 20), minute=rng.randint(0, 59)))
                sales.append({"id": len(sales) + 1, "order_id": f"ORD-{current.strftime('%Y%m%d')}-{branch_id:02d}-{product_index:03d}-{len(sales):06d}", "sold_at": sold_at, "branch_id": branch_id, "product_id": product_index + 1, "quantity": quantity, "unit_price": product["unit_price"], "discount_amount": discount})
    recent_start = end - timedelta(days=29)
    recent_units: dict[tuple[int, int], int] = {}
    for row in sales:
        if row["sold_at"].date() >= recent_start:
            key = (row["branch_id"], row["product_id"])
            recent_units[key] = recent_units.get(key, 0) + row["quantity"]
    inventory: list[dict] = []
    for branch_id in range(1, len(branches) + 1):
        for product_id in range(1, len(products) + 1):
            avg_daily = recent_units.get((branch_id, product_id), 0) / 30
            lead_time = rng.randint(2, 9)
            safety = rng.randint(2, 14)
            if avg_daily == 0:
                stock = rng.randint(15, 80)
            else:
                multiplier = rng.choice([0.65, 0.85, 1.05, 1.35, 1.9])
                stock = max(0, round(avg_daily * lead_time * multiplier + safety * rng.uniform(0.6, 1.5)))
            inventory.append({"id": len(inventory) + 1, "branch_id": branch_id, "product_id": product_id, "stock_on_hand": stock, "lead_time_days": lead_time, "safety_stock_units": safety})
    return branches, products, sales, inventory


def seed_database(url: str | None = None, reset: bool = True) -> None:
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        if reset:
            session.query(Inventory).delete(synchronize_session=False)
            session.query(Sale).delete(synchronize_session=False)
            session.query(Product).delete(synchronize_session=False)
            session.query(Branch).delete(synchronize_session=False)
            session.commit()
        if session.query(Branch).count() > 0:
            return
        branches, products, sales, inventory = make_seed_data()
        session.bulk_insert_mappings(Branch, branches)
        session.bulk_insert_mappings(Product, products)
        session.bulk_insert_mappings(Sale, sales)
        session.bulk_insert_mappings(Inventory, inventory)
        session.commit()
        print(f"Seeded {len(branches)} branches, {len(products)} products, {len(sales)} sales, and {len(inventory)} inventory rows.")


if __name__ == "__main__":
    seed_database(reset=os.getenv("SEED_RESET", "true").lower() in {"1", "true", "yes"})
