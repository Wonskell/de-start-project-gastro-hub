CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS mart;

CREATE TABLE IF NOT EXISTS raw.restaurants (
    restaurant_id integer PRIMARY KEY,
    restaurant_name text NOT NULL,
    city text NOT NULL,
    restaurant_type text NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.products (
    product_id integer PRIMARY KEY,
    product_name text NOT NULL,
    category text NOT NULL,
    list_price numeric(10, 2) NOT NULL
);

-- Keep source rows as received so staging can detect duplicate business keys
-- and quarantine invalid records without losing the original payload.
CREATE TABLE IF NOT EXISTS raw.order_lines (
    source_row_id bigserial PRIMARY KEY,
    order_line_id integer NOT NULL,
    order_id integer NOT NULL,
    restaurant_id integer NOT NULL,
    product_id integer NOT NULL,
    ordered_at timestamp NOT NULL,
    quantity integer,
    unit_price numeric(10, 2)
);

CREATE TABLE IF NOT EXISTS staging.order_lines (
    order_line_id integer PRIMARY KEY,
    order_id integer NOT NULL,
    restaurant_id integer NOT NULL,
    product_id integer NOT NULL,
    order_date date NOT NULL,
    quantity integer NOT NULL,
    unit_price numeric(10, 2) NOT NULL,
    sales_amount numeric(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.rejected_order_lines (
    source_row_id bigint PRIMARY KEY,
    order_line_id integer,
    reject_reason text NOT NULL,
    raw_payload jsonb NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.dim_restaurant (
    restaurant_id integer PRIMARY KEY,
    restaurant_name text NOT NULL,
    city text NOT NULL,
    restaurant_type text NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.dim_product (
    product_id integer PRIMARY KEY,
    product_name text NOT NULL,
    category text NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.dim_date (
    date_key integer PRIMARY KEY,
    full_date date UNIQUE NOT NULL,
    year integer NOT NULL,
    month integer NOT NULL,
    day integer NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.fact_sales (
    order_line_id integer PRIMARY KEY,
    order_id integer NOT NULL,
    date_key integer NOT NULL REFERENCES mart.dim_date(date_key),
    restaurant_id integer NOT NULL REFERENCES mart.dim_restaurant(restaurant_id),
    product_id integer NOT NULL REFERENCES mart.dim_product(product_id),
    quantity integer NOT NULL,
    unit_price numeric(10, 2) NOT NULL,
    sales_amount numeric(12, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.daily_sales (
    date_key integer NOT NULL REFERENCES mart.dim_date(date_key),
    restaurant_id integer NOT NULL REFERENCES mart.dim_restaurant(restaurant_id),
    order_count integer NOT NULL,
    item_count integer NOT NULL,
    revenue numeric(14, 2) NOT NULL,
    PRIMARY KEY (date_key, restaurant_id)
);
