from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.sdk import dag, task
from airflow.providers.postgres.hooks.postgres import PostgresHook

from gastrohub import pipeline, quality, source

DATA_DIR = Path("/tmp/gastrohub-dwh/source")
TRANSFORM_SQL = Path("/opt/airflow/sql/transform.sql")


def _warehouse_connection():
    return PostgresHook(postgres_conn_id="warehouse").get_conn()


@dag(
    dag_id="gastrohub_dwh",
    description="Generate, load, transform, and validate a synthetic restaurant sales warehouse.",
    start_date=pendulum.datetime(2025, 1, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=1)},
    tags=["portfolio", "postgres", "batch-etl"],
)
def gastrohub_dwh():
    @task
    def generate_source():
        counts = source.generate_source_data(DATA_DIR)
        print(f"Generated deterministic input files: {counts}")
        return counts

    @task
    def load_raw():
        connection = _warehouse_connection()
        try:
            counts = pipeline.load_raw(connection, DATA_DIR)
            print(f"Loaded raw tables: {counts}")
            return counts
        finally:
            connection.close()

    @task
    def transform_layers():
        connection = _warehouse_connection()
        try:
            pipeline.run_sql_file(connection, TRANSFORM_SQL)
            counts = pipeline.count_rows(
                connection,
                (
                    "staging.order_lines",
                    "staging.rejected_order_lines",
                    "mart.fact_sales",
                    "mart.daily_sales",
                ),
            )
            print(f"Built warehouse layers: {counts}")
            return counts
        finally:
            connection.close()

    @task
    def validate_warehouse():
        connection = _warehouse_connection()
        try:
            summary = quality.run_quality_checks(connection)
            print(f"Data quality checks passed: {summary}")
            return summary
        finally:
            connection.close()

    generated = generate_source()
    loaded = load_raw()
    transformed = transform_layers()
    validated = validate_warehouse()
    generated >> loaded >> transformed >> validated


gastrohub_dwh()
