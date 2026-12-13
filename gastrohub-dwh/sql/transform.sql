BEGIN;

TRUNCATE mart.daily_sales, mart.fact_sales, mart.dim_date,
         mart.dim_product, mart.dim_restaurant;
TRUNCATE staging.order_lines, staging.rejected_order_lines;

WITH ranked AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (
            PARTITION BY o.order_line_id
            ORDER BY o.source_row_id
        ) AS duplicate_rank,
        CASE
            WHEN o.quantity IS NULL OR o.quantity <= 0 THEN 'invalid_quantity'
            WHEN o.unit_price IS NULL OR o.unit_price < 0 THEN 'invalid_unit_price'
            WHEN NOT EXISTS (
                SELECT 1 FROM raw.restaurants r
                WHERE r.restaurant_id = o.restaurant_id
            ) THEN 'unknown_restaurant'
            WHEN NOT EXISTS (
                SELECT 1 FROM raw.products p
                WHERE p.product_id = o.product_id
            ) THEN 'unknown_product'
            ELSE NULL
        END AS validation_error
    FROM raw.order_lines o
)
INSERT INTO staging.rejected_order_lines (
    source_row_id, order_line_id, reject_reason, raw_payload
)
SELECT
    source_row_id,
    order_line_id,
    CASE
        WHEN duplicate_rank > 1 THEN 'duplicate_order_line_id'
        ELSE validation_error
    END,
    to_jsonb(ranked)
FROM ranked
WHERE duplicate_rank > 1 OR validation_error IS NOT NULL;

WITH ranked AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (
            PARTITION BY o.order_line_id
            ORDER BY o.source_row_id
        ) AS duplicate_rank
    FROM raw.order_lines o
),
valid_rows AS (
    SELECT r.*
    FROM ranked r
    WHERE r.duplicate_rank = 1
      AND r.quantity > 0
      AND r.unit_price >= 0
      AND EXISTS (
          SELECT 1 FROM raw.restaurants s
          WHERE s.restaurant_id = r.restaurant_id
      )
      AND EXISTS (
          SELECT 1 FROM raw.products p
          WHERE p.product_id = r.product_id
      )
)
INSERT INTO staging.order_lines (
    order_line_id, order_id, restaurant_id, product_id,
    order_date, quantity, unit_price, sales_amount
)
SELECT
    order_line_id,
    order_id,
    restaurant_id,
    product_id,
    ordered_at::date,
    quantity,
    unit_price,
    ROUND(quantity * unit_price, 2)
FROM valid_rows;

INSERT INTO mart.dim_restaurant (
    restaurant_id, restaurant_name, city, restaurant_type
)
SELECT restaurant_id, BTRIM(restaurant_name), BTRIM(city), restaurant_type
FROM raw.restaurants;

INSERT INTO mart.dim_product (product_id, product_name, category)
SELECT product_id, BTRIM(product_name), BTRIM(category)
FROM raw.products;

INSERT INTO mart.dim_date (date_key, full_date, year, month, day)
SELECT DISTINCT
    TO_CHAR(order_date, 'YYYYMMDD')::integer,
    order_date,
    EXTRACT(YEAR FROM order_date)::integer,
    EXTRACT(MONTH FROM order_date)::integer,
    EXTRACT(DAY FROM order_date)::integer
FROM staging.order_lines;

INSERT INTO mart.fact_sales (
    order_line_id, order_id, date_key, restaurant_id, product_id,
    quantity, unit_price, sales_amount
)
SELECT
    order_line_id,
    order_id,
    TO_CHAR(order_date, 'YYYYMMDD')::integer,
    restaurant_id,
    product_id,
    quantity,
    unit_price,
    sales_amount
FROM staging.order_lines;

INSERT INTO mart.daily_sales (
    date_key, restaurant_id, order_count, item_count, revenue
)
SELECT
    date_key,
    restaurant_id,
    COUNT(DISTINCT order_id),
    SUM(quantity),
    SUM(sales_amount)
FROM mart.fact_sales
GROUP BY date_key, restaurant_id;

COMMIT;
