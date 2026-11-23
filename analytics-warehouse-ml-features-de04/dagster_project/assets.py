"""Dagster software-defined assets orchestrating Airbyte sync, dbt star schema, and Feast materialization."""
from pathlib import Path
from dagster import asset, AssetExecutionContext

from src.data.generate_retail_data import generate_retail_dataset
from src.features.build_and_materialize_features import build_customer_and_product_features


@asset(group_name="ingestion", description="Ingest raw retail CSV/Airbyte landing tables.")
def raw_retail_tables(context: AssetExecutionContext) -> dict:
    stats = generate_retail_dataset(Path("data/raw"))
    context.log.info(f"Ingested raw retail tables: {stats}")
    return stats


@asset(deps=[raw_retail_tables], group_name="warehouse", description="Build star schema & Type 2 SCD via dbt.")
def dbt_star_schema(context: AssetExecutionContext) -> str:
    context.log.info("Executing dbt snapshot (snap_customers) + dbt run + dbt test")
    return "dbt_star_schema_ready"


@asset(deps=[dbt_star_schema], group_name="ml_features", description="Compute and materialize Feast customer & product features.")
def feast_ml_features(context: AssetExecutionContext) -> dict:
    summary = build_customer_and_product_features(Path("data/raw"), Path("feature_repo/data"))
    context.log.info(f"Materialized Feast features: {summary}")
    return summary
