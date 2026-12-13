from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

RESTAURANTS = [
    {"restaurant_id": 1, "restaurant_name": "North Cafe", "city": "Kazan", "restaurant_type": "coffee_shop"},
    {"restaurant_id": 2, "restaurant_name": "Central Kitchen", "city": "Moscow", "restaurant_type": "restaurant"},
    {"restaurant_id": 3, "restaurant_name": "South Pizzeria", "city": "Krasnodar", "restaurant_type": "pizzeria"},
]

PRODUCTS = [
    {"product_id": 1, "product_name": "Cappuccino", "category": "coffee", "list_price": "220.00"},
    {"product_id": 2, "product_name": "Americano", "category": "coffee", "list_price": "170.00"},
    {"product_id": 3, "product_name": "Cheesecake", "category": "dessert", "list_price": "310.00"},
    {"product_id": 4, "product_name": "Caesar Salad", "category": "food", "list_price": "460.00"},
    {"product_id": 5, "product_name": "Margherita", "category": "pizza", "list_price": "590.00"},
    {"product_id": 6, "product_name": "Pepperoni", "category": "pizza", "list_price": "680.00"},
]

ORDER_COUNT = 120
LINES_PER_ORDER = 2
DEFAULT_SEED = 2026


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError(f"Refusing to write an empty source file: {path}")
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def generate_source_data(output_dir: Path, seed: int = DEFAULT_SEED) -> dict[str, int]:
    """Create a deterministic synthetic snapshot, including rows for DQ handling."""
    rng = random.Random(seed)
    base_date = date(2025, 1, 1)
    order_lines: list[dict[str, Any]] = []
    line_id = 1

    for order_id in range(1, ORDER_COUNT + 1):
        restaurant_id = rng.choice(RESTAURANTS)["restaurant_id"]
        ordered_at = base_date + timedelta(days=rng.randrange(90))
        for _ in range(LINES_PER_ORDER):
            product = rng.choice(PRODUCTS)
            quantity = rng.randint(1, 5)
            base_cents = int(Decimal(product["list_price"]) * 100)
            price_cents = base_cents * rng.choice((90, 100, 110)) // 100
            order_lines.append(
                {
                    "order_line_id": line_id,
                    "order_id": order_id,
                    "restaurant_id": restaurant_id,
                    "product_id": product["product_id"],
                    "ordered_at": f"{ordered_at.isoformat()} 12:00:00",
                    "quantity": quantity,
                    "unit_price": f"{Decimal(price_cents) / 100:.2f}",
                }
            )
            line_id += 1

    # Duplicate business keys and a deliberately invalid row exercise staging rules.
    order_lines.extend(dict(row) for row in order_lines[:3])
    order_lines.append(
        {
            "order_line_id": 9999,
            "order_id": 9999,
            "restaurant_id": 999,
            "product_id": 999,
            "ordered_at": "2025-03-31 12:00:00",
            "quantity": 0,
            "unit_price": "-5.00",
        }
    )

    _write_csv(output_dir / "restaurants.csv", RESTAURANTS)
    _write_csv(output_dir / "products.csv", PRODUCTS)
    _write_csv(output_dir / "order_lines.csv", order_lines)

    return {
        "restaurants": len(RESTAURANTS),
        "products": len(PRODUCTS),
        "source_order_lines": len(order_lines),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate deterministic Gastro Hub source CSV files.")
    parser.add_argument("--output-dir", type=Path, default=Path("data/source"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    counts = generate_source_data(args.output_dir, args.seed)
    print(f"Generated source data: {counts}")


if __name__ == "__main__":
    main()
