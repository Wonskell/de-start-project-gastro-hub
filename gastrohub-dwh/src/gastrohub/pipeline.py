from __future__ import annotations

from pathlib import Path
from typing import Iterable

COPY_FILES = (
    (
        "restaurants.csv",
        "raw.restaurants",
        "restaurant_id, restaurant_name, city, restaurant_type",
    ),
    (
        "products.csv",
        "raw.products",
        "product_id, product_name, category, list_price",
    ),
    (
        "order_lines.csv",
        "raw.order_lines",
        "order_line_id, order_id, restaurant_id, product_id, ordered_at, quantity, unit_price",
    ),
)


def load_raw(conn, data_dir: Path) -> dict[str, int]:
    """Replace the raw snapshot and copy each generated CSV into PostgreSQL."""
    counts: dict[str, int] = {}
    with conn.cursor() as cursor:
        cursor.execute(
            "TRUNCATE raw.order_lines, raw.products, raw.restaurants RESTART IDENTITY"
        )
        for filename, table_name, columns in COPY_FILES:
            file_path = data_dir / filename
            if not file_path.exists():
                raise FileNotFoundError(f"Source file not found: {file_path}")
            with file_path.open("r", encoding="utf-8", newline="") as source_file:
                copy_sql = f"COPY {table_name} ({columns}) FROM STDIN WITH (FORMAT CSV, HEADER TRUE)"
                if hasattr(cursor, "copy_expert"):  # psycopg2 compatibility
                    cursor.copy_expert(copy_sql, source_file)
                else:  # psycopg3
                    with cursor.copy(copy_sql) as copy:
                        for chunk in iter(lambda: source_file.read(8192), ""):
                            copy.write(chunk)
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            counts[table_name] = cursor.fetchone()[0]
    conn.commit()
    return counts


def run_sql_file(conn, sql_path: Path) -> None:
    """Execute a checked-in SQL transformation script in one transaction."""
    if not sql_path.exists():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")
    with conn.cursor() as cursor:
        cursor.execute(sql_path.read_text(encoding="utf-8"))
    conn.commit()


def count_rows(conn, tables: Iterable[str]) -> dict[str, int]:
    """Return row counts for the pipeline summary."""
    result: dict[str, int] = {}
    with conn.cursor() as cursor:
        for table_name in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            result[table_name] = cursor.fetchone()[0]
    return result
