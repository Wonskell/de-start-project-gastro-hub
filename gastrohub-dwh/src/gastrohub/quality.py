from __future__ import annotations


class DataQualityError(RuntimeError):
    """Raised when a warehouse quality assertion fails."""


CHECKS = (
    (
        "raw rows are accounted for",
        """
        SELECT ABS(
            (SELECT COUNT(*) FROM raw.order_lines)
            - (SELECT COUNT(*) FROM staging.order_lines)
            - (SELECT COUNT(*) FROM staging.rejected_order_lines)
        )
        """,
    ),
    (
        "staging business keys are unique",
        """
        SELECT COUNT(*) FROM (
            SELECT order_line_id
            FROM staging.order_lines
            GROUP BY order_line_id
            HAVING COUNT(*) > 1
        ) duplicates
        """,
    ),
    (
        "staging measures are valid",
        """
        SELECT COUNT(*)
        FROM staging.order_lines
        WHERE quantity <= 0
           OR unit_price < 0
           OR sales_amount <> ROUND(quantity * unit_price, 2)
        """,
    ),
    (
        "rejected rows have a reason",
        """
        SELECT COUNT(*)
        FROM staging.rejected_order_lines
        WHERE reject_reason IS NULL OR BTRIM(reject_reason) = ''
        """,
    ),
    (
        "facts match valid staging rows",
        """
        SELECT ABS(
            (SELECT COUNT(*) FROM staging.order_lines)
            - (SELECT COUNT(*) FROM mart.fact_sales)
        )
        """,
    ),
    (
        "facts have valid dimensions",
        """
        SELECT COUNT(*)
        FROM mart.fact_sales f
        LEFT JOIN mart.dim_date d ON d.date_key = f.date_key
        LEFT JOIN mart.dim_restaurant r ON r.restaurant_id = f.restaurant_id
        LEFT JOIN mart.dim_product p ON p.product_id = f.product_id
        WHERE d.date_key IS NULL OR r.restaurant_id IS NULL OR p.product_id IS NULL
        """,
    ),
    (
        "daily mart reconciles to facts",
        """
        WITH expected AS (
            SELECT date_key, restaurant_id,
                   COUNT(DISTINCT order_id) AS order_count,
                   SUM(quantity) AS item_count,
                   SUM(sales_amount) AS revenue
            FROM mart.fact_sales
            GROUP BY date_key, restaurant_id
        )
        SELECT COUNT(*)
        FROM expected e
        FULL JOIN mart.daily_sales d
          USING (date_key, restaurant_id)
        WHERE e.date_key IS NULL
           OR d.date_key IS NULL
           OR e.order_count <> d.order_count
           OR e.item_count <> d.item_count
           OR ABS(e.revenue - d.revenue) > 0.01
        """,
    ),
)


def run_quality_checks(conn) -> dict[str, int]:
    """Execute fail-fast SQL checks and return useful counts for Airflow logs."""
    failures: list[str] = []
    with conn.cursor() as cursor:
        for name, query in CHECKS:
            cursor.execute(query)
            violations = int(cursor.fetchone()[0])
            print(f"{'PASS' if violations == 0 else 'FAIL'}: {name} ({violations})")
            if violations:
                failures.append(f"{name}: {violations} violation(s)")

        cursor.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM raw.order_lines),
                (SELECT COUNT(*) FROM staging.order_lines),
                (SELECT COUNT(*) FROM staging.rejected_order_lines),
                (SELECT COUNT(*) FROM mart.fact_sales)
            """
        )
        raw_count, staged_count, rejected_count, fact_count = cursor.fetchone()

    if failures:
        raise DataQualityError("; ".join(failures))

    return {
        "raw_order_lines": raw_count,
        "valid_order_lines": staged_count,
        "rejected_order_lines": rejected_count,
        "fact_rows": fact_count,
    }
