"""Export the same deterministic synthetic seed data to CSV files for inspection."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.seed import make_seed_data  # noqa: E402


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    branches, products, sales, inventory = make_seed_data()
    output = ROOT / "data" / "generated"
    write_csv(output / "branches.csv", branches)
    write_csv(output / "products.csv", products)
    write_csv(output / "sales.csv", sales)
    write_csv(output / "inventory.csv", inventory)
    print(f"Wrote generated demo CSVs to {output}")
