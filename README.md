![ci](https://github.com/Hemanth4994/analytics-warehouse-ml-features/actions/workflows/ci.yml/badge.svg)

# Analytics Warehouse with ML Feature Platform

A full-scale retail analytics warehouse and reusable ML feature platform running live on the **Kaggle Brazilian E-Commerce Public Dataset by Olist** (`112,650` order items across `98,666` orders, `96,096` distinct customers, `32,951` products, and `3,095` sellers), with dbt star schema + 5-pass Type 2 SCD customer history, Dagster asset orchestration, dbt MetricFlow semantic metrics, Feast offline/online feature store, and Metabase-ready SQL queries, tested on DuckDB.

## Tech Stack
- **Ingestion:** Kaggle Olist CSV loader (`src/data/load_olist_data.py`) + PostgreSQL `COPY` / DuckDB loader (`src/data/warehouse_loader.py`)
- **Warehouse & Modeling:** PostgreSQL (`de04-warehouse-postgres`) or embedded DuckDB + dbt (both run here; a BigQuery target is config only, not run) (`dbt_warehouse/`: `fact_sales`, `dim_customer` via Type 2 SCD `snap_customers`, `dim_product`, `dim_store`, `dim_date`, `metricflow_time_spine`)
- **Orchestration:** Dagster Software-Defined Assets (`raw_retail_tables` → `dbt_star_schema` → `feast_ml_features`) & daily cron schedule (`dagster_project/`)
- **Semantic Layer:** dbt MetricFlow Semantic Models (`sem_sales_metrics.yml`: `revenue`, `gross_margin_pct` [merchandise share of revenue], `repeat_customer_rate`)
- **ML Feature Store:** Feast (`feature_repo/`: Offline Parquet sourced from dbt `fact_sales` & `dim_customer` + Online SQLite)
- **BI & Visualization:** Metabase (`http://localhost:3000`) + Docker Compose (`docker-compose.yml`, `metabase/queries/`)

## Verified Olist Live Results
- **Star Schema & SCD Type 2:** `112,650` `fact_sales` rows (`3,639` historical + `109,011` current SCD2 point-in-time joins), `99,075` `dim_customer` versions (`96,096` active + `2,979` historical), `32,951` `dim_product`, `3,095` `dim_store`, `616` `dim_date` — **19/19 dbt tests passing**.
- **Executive KPIs:** `15,843,553.24` BRL total revenue (`price + freight_value`), `2,251,909.54` BRL observed freight cost, `13,591,643.70` BRL merchandise value (excl. freight) = 85.79% of revenue, `3.05%` repeat customer rate (`2,913 / 95,420`).
- **Feast ML Features:** `95,420` customer RFM rows and `32,951` product velocity rows materialized to SQLite online store (`58.25 ms` online batch lookup).
- **Automated Tests:** `5/5` `unittest` cases passing (`$env:PYTHONPATH="."; python -m unittest discover -v tests`).

Olist has no customer change feed, so SCD2 history is derived from changes in city, zip and an order-count loyalty tier across each customer's orders; the snapshot is replayed in passes and rebuilt on every run. The semantic metric and column names `gross_margin`, `gross_margin_pct`, and the Feast feature `avg_margin_pct` keep their original names for compatibility with existing queries and downstream consumers, while their labels reflect merchandise value (excl. freight) and merchandise share of revenue.

See [docs/MODEL_DOCUMENTATION.md](docs/MODEL_DOCUMENTATION.md) for data definitions and freight vs. merchandise value accounting, and [docs/TEST_AND_PERFORMANCE_RESULTS.md](docs/TEST_AND_PERFORMANCE_RESULTS.md) for measured runtimes and benchmarks.

## Quick Start (Windows PowerShell)
```powershell
Copy-Item .env.example .env
# Place Kaggle Olist CSVs in data/raw/ (gitignored)
docker compose up -d                      # Start PostgreSQL warehouse (:5435) and Metabase (:3000)
python -m src.data.load_olist_data        # Conform Kaggle Olist CSVs with SCD2 customer history
python -m src.data.warehouse_loader       # Load raw_retail tables into PostgreSQL
python -m src.data.dbt_runner             # Replay 5-pass dbt snapshot + dbt run + dbt test
python -m src.features.build_and_materialize_features  # Build Parquet from dbt marts + Feast apply/materialize/verify
# Or execute the full Dagster pipeline end-to-end on DuckDB:
$env:PYTHONPATH="."; $env:DBT_TARGET="duckdb"; $env:DAGSTER_HOME="$PWD\.dagster_home"
New-Item -ItemType Directory -Force $env:DAGSTER_HOME
dagster asset materialize --select "raw_retail_tables,dbt_star_schema,feast_ml_features" -m dagster_project.definitions -d .
$env:PYTHONPATH="."; python -m unittest discover -v tests
```

## Config files: what ran and what did not
- Not run: `airbyte/` (`source_olist_csv.json`, `destination_bigquery.json`, `connection_config.json`) — declarative Airbyte sync specs; local runs load CSVs directly via `src/data/load_olist_data.py` and `src/data/warehouse_loader.py`.
- Run: `metabase/queries/` — two SQL queries, executed against PostgreSQL, DuckDB and a live local Metabase `v0.50.20` container (`POST /api/dataset`, `647.27 ms` and `437.10 ms`).
- Not imported: `metabase/dashboard_executive_sales.json` — static declarative dashboard spec (not imported by an automated loader).
- Not run: `dbt_warehouse/profiles.yml` (`bigquery` target) — BigQuery service-account output configuration; local execution ran against the `local` (PostgreSQL) and `duckdb` targets.
