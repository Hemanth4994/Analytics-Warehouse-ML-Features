# DE-04: Analytics Warehouse with ML Feature Platform

A retail analytics warehouse and reusable ML feature platform built on an Olist-aligned dataset with Airbyte ingestion, dbt star schema + Type 2 SCD customer history, Dagster asset orchestration, a dbt semantic layer, Feast online/offline feature store, and Metabase dashboards.

## Tech Stack
- **Ingestion:** Airbyte (CSV -> BigQuery / Snowflake raw layer)
- **Warehouse & Modeling:** BigQuery / Snowflake + dbt (Star Schema + Type 2 SCD Snapshots)
- **Orchestration:** Dagster Software-Defined Assets & Schedules
- **Semantic Layer:** dbt Semantic Models (`revenue`, `gross_margin_pct`, `repeat_customer_rate`)
- **ML Feature Store:** Feast (Offline Parquet + Online SQLite/Redis)
- **BI & Visualization:** Metabase + Docker Compose

## Quick Start
```bash
cp .env.example .env
make init-data        # Generate deterministic retail dataset with SCD Type 2 history
make build-features   # Materialize Feast customer/product feature tables & semantic KPIs
make test             # Run automated unit tests
make up               # Launch Metabase & Redis online store via Docker Compose
```
