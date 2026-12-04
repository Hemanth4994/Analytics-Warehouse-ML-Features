"""Dagster software-defined assets orchestrating Olist ingestion, dbt star schema, and Feast materialization."""
import os
from pathlib import Path
from dagster import asset, AssetExecutionContext

from src.data.generate_retail_data import generate_retail_dataset
from src.data.load_olist_data import load_olist_dataset, REQUIRED_OLIST_FILES
from src.data.warehouse_loader import load_raw_tables_to_postgres, load_raw_tables_to_duckdb
from src.data.dbt_runner import run_dbt_pipeline
from src.features.build_and_materialize_features import (
    build_customer_and_product_features,
    build_features_from_warehouse,
    apply_materialize_and_verify_feast,
)


@asset(group_name="ingestion", description="Ingest Kaggle Olist CSVs (or synthetic fallback) and load raw warehouse tables.")
def raw_retail_tables(context: AssetExecutionContext) -> dict:
    raw_dir = Path("data/raw")
    if all((raw_dir / fname).exists() for fname in REQUIRED_OLIST_FILES):
        stats = load_olist_dataset(raw_dir)
    else:
        stats = generate_retail_dataset(raw_dir)

    target = os.getenv("DBT_TARGET", "local")
    if target == "duckdb":
        wh_counts = load_raw_tables_to_duckdb(raw_dir, Path("data/warehouse/retail_warehouse.duckdb"))
    elif target == "local":
        wh_counts = load_raw_tables_to_postgres(raw_dir)
    else:
        wh_counts = {}

    result = {"source_stats": stats, "warehouse_target": target, "warehouse_raw_counts": wh_counts}
    context.log.info(f"Ingested and loaded raw retail tables: {result}")
    return result


@asset(deps=[raw_retail_tables], group_name="warehouse", description="Build star schema & Type 2 SCD via dbt snapshot + run + test.")
def dbt_star_schema(context: AssetExecutionContext) -> dict:
    target = os.getenv("DBT_TARGET", "local")
    duck_path = Path("data/warehouse/retail_warehouse.duckdb") if target == "duckdb" else None
    summary = run_dbt_pipeline(Path("dbt_warehouse"), target=target, duckdb_path=duck_path)
    context.log.info(f"Executed dbt pipeline: {summary}")
    return summary


@asset(deps=[dbt_star_schema], group_name="ml_features", description="Compute Feast features from dbt fact_sales & dim_customer, materialize, and verify.")
def feast_ml_features(context: AssetExecutionContext) -> dict:
    target = os.getenv("DBT_TARGET", "local")
    out_dir = Path("feature_repo/data")
    if target == "duckdb":
        feature_summary = build_features_from_warehouse(
            out_dir,
            target="duckdb",
            duckdb_path=Path("data/warehouse/retail_warehouse.duckdb"),
        )
    elif target == "local":
        feature_summary = build_features_from_warehouse(out_dir, target="local")
    else:
        feature_summary = build_customer_and_product_features(Path("data/raw"), out_dir)
    feast_verify = apply_materialize_and_verify_feast(Path("feature_repo"))
    result = {**feature_summary, "feast_verification": {
        "apply_sec": feast_verify["apply_sec"],
        "materialize_sec": feast_verify["materialize_sec"],
        "offline_sec": feast_verify["offline_sec"],
        "online_ms": feast_verify["online_ms"],
    }}
    context.log.info(f"Materialized Feast features: {result}")
    return result
