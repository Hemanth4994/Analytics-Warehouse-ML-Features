"""Load conformed raw CSV tables into PostgreSQL (raw_retail schema) and/or DuckDB."""
import os
from pathlib import Path
from typing import Dict
import duckdb
import psycopg2


POSTGRES_RAW_DDL = {
    "stores": """
        CREATE TABLE raw_retail.stores (
            store_id TEXT PRIMARY KEY,
            store_name TEXT NOT NULL,
            region TEXT NOT NULL,
            state TEXT NOT NULL,
            city TEXT,
            zip_code_prefix TEXT
        )
    """,
    "products": """
        CREATE TABLE raw_retail.products (
            product_id TEXT PRIMARY KEY,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            category_pt TEXT,
            unit_price NUMERIC(12, 2) NOT NULL,
            unit_cost NUMERIC(12, 2) NOT NULL,
            avg_item_price NUMERIC(12, 2),
            weight_g NUMERIC(12, 1)
        )
    """,
    "customers": """
        CREATE TABLE raw_retail.customers (
            customer_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            city TEXT NOT NULL,
            state TEXT NOT NULL,
            zip_code_prefix TEXT,
            loyalty_tier TEXT NOT NULL,
            updated_at TIMESTAMP NOT NULL
        )
    """,
    "sales": """
        CREATE TABLE raw_retail.sales (
            sale_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            product_id TEXT NOT NULL,
            store_id TEXT NOT NULL,
            order_status TEXT NOT NULL,
            sale_timestamp TIMESTAMP NOT NULL,
            sale_date DATE NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price NUMERIC(12, 2) NOT NULL,
            freight_value NUMERIC(12, 2) NOT NULL,
            discount_rate NUMERIC(6, 4) NOT NULL,
            revenue NUMERIC(12, 2) NOT NULL,
            cost NUMERIC(12, 2) NOT NULL,
            gross_margin NUMERIC(12, 2) NOT NULL
        )
    """,
}


def get_postgres_connection():
    return psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", "5435")),
        dbname=os.getenv("PG_DATABASE", "retail_warehouse"),
        user=os.getenv("PG_USER", "de04"),
        password=os.getenv("PG_PASSWORD", "de04_warehouse"),
    )


def load_raw_tables_to_postgres(raw_dir: Path) -> Dict[str, int]:
    """Load stores.csv, products.csv, customers.csv, and sales.csv into PostgreSQL raw_retail schema via COPY."""
    counts: Dict[str, int] = {}
    with get_postgres_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS raw_retail;")
            cur.execute("CREATE SCHEMA IF NOT EXISTS snapshots;")
            cur.execute("CREATE SCHEMA IF NOT EXISTS analytics_marts;")
            for table, ddl in POSTGRES_RAW_DDL.items():
                csv_path = raw_dir / f"{table}.csv"
                if not csv_path.exists():
                    raise FileNotFoundError(f"Expected conformed CSV missing: {csv_path}")
                cur.execute(f"DROP TABLE IF EXISTS raw_retail.{table} CASCADE;")
                cur.execute(ddl)
                with csv_path.open("r", encoding="utf-8") as fh:
                    cur.copy_expert(
                        f"COPY raw_retail.{table} FROM STDIN WITH (FORMAT csv, HEADER true)",
                        fh,
                    )
                cur.execute(f"SELECT COUNT(*) FROM raw_retail.{table};")
                counts[table] = int(cur.fetchone()[0])

            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_raw_customers_id_ts "
                "ON raw_retail.customers (customer_id, updated_at);"
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_raw_sales_cust_ts "
                "ON raw_retail.sales (customer_id, sale_timestamp);"
            )
        conn.commit()
    return counts


def load_raw_tables_to_duckdb(raw_dir: Path, db_path: Path) -> Dict[str, int]:
    """Load conformed raw CSVs into a local DuckDB database under raw_retail schema."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    counts: Dict[str, int] = {}
    with duckdb.connect(str(db_path)) as con:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw_retail;")
        con.execute("CREATE SCHEMA IF NOT EXISTS snapshots;")
        con.execute("CREATE SCHEMA IF NOT EXISTS analytics_marts;")
        for table in POSTGRES_RAW_DDL:
            csv_path = (raw_dir / f"{table}.csv").resolve().as_posix()
            con.execute(
                f"CREATE OR REPLACE TABLE raw_retail.{table} AS "
                f"SELECT * FROM read_csv_auto('{csv_path}', header=true);"
            )
            counts[table] = int(con.execute(f"SELECT COUNT(*) FROM raw_retail.{table};").fetchone()[0])
    return counts


if __name__ == "__main__":
    print("Postgres loaded:", load_raw_tables_to_postgres(Path("data/raw")))
