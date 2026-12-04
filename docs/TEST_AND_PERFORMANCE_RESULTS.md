# DE-04 Test & Performance Results

## 1. Automated Unit Test Verification (`python -m unittest discover -v tests`)
- **Total Tests Executed:** 5
- **Passed:** 5 / 5 (`OK`)
- **Covered Scenarios:**
  1. `test_olist_loader_conforms_tables_and_scd2_history` — Verified Kaggle Olist CSV conforming, Brazilian macro-region mapping, Portuguese→English + `uncategorized` product mapping, merchandise value (item price total) vs. freight accounting, and same-second split-checkout coalescing.
  2. `test_scd2_point_in_time_join_and_metabase_sql_execution` — Verified DuckDB star-schema Type 2 SCD point-in-time joins (`valid_from <= sale_timestamp < valid_to`) and live execution of both Metabase SQL scripts.
  3. `test_semantic_kpis_and_feature_parquet_build` — Verified reusable semantic KPI computation and offline feature Parquet table generation (`customer_features.parquet` and `product_features.parquet`, without calling Feast).
  4. `test_type2_scd_preserves_history_and_current_flag` — Verified historical and active (`Platinum`) customer versions, `valid_from`/`valid_to` boundaries, and active-row uniqueness.
  5. `test_yaml_and_json_configs_valid` — Verified syntax validity of `docker-compose.yml`, dbt warehouse/semantic configs, Feast `feature_store.yaml`, Airbyte JSON specs, and Metabase dashboard spec.

## 2. Live Kaggle Olist Ingestion & Warehouse Pipeline (`Dagster` + `dbt` + `PostgreSQL`)
- **Dataset Scope (`data/raw/olist_*.csv`):** `3,095` sellers (`stores`), `32,951` products, `96,096` distinct `customer_unique_id`s (`99,075` Type 2 SCD customer versions across `2,740` multi-version customers, max `5` versions), `112,650` line-item sales across `98,666` orders (`2016-09-04` to `2018-09-03`).
- **End-to-End Dagster Materialization (`dagster asset materialize`, run `5531d079-1aae-4cf9-a64b-282d647ed173`, total `1m 43s`):**
  - `raw_retail_tables`: `11.96s` — Conformed Olist CSVs and loaded `raw_retail` tables into PostgreSQL (`de04-warehouse-postgres`).
  - `dbt_star_schema`: `33.09s`
    - `dbt snapshot` (5 SCD2 replay passes): `24.42s` (`96,096 + 2,740 + 221 + 17 + 1 = 99,075` rows in `snapshots.snap_customers`)
    - `dbt run`: `5.239s` (`PASS=6 WARN=0 ERROR=0` — `dim_customer`: `99,075` [`96,096` current, `2,979` historical], `dim_product`: `32,951`, `dim_store`: `3,095`, `dim_date`: `616`, `metricflow_time_spine`: `4,018`, `fact_sales`: `112,650`)
    - `dbt test`: `2.87s` (`PASS=19 WARN=0 ERROR=0` — 100% key uniqueness, non-null `customer_sk`, and foreign-key referential integrity)
  - **SCD Type 2 Fact Attribution:** `3,639` historical line items (`446,931.52` BRL) linked to closed `is_current=false` customer versions; `109,011` line items (`15,396,621.72` BRL) linked to `is_current=true` versions (`112,650` total; `0` orphan rows).

## 3. Verified Semantic KPIs & Metabase Live Query Benchmarks
> Note: Olist lacks wholesale unit COGS, so `cost` tracks observed `freight_value`, `gross_margin` tracks **Merchandise Value (excl. freight)** (`price`), and `gross_margin_pct` measures **Merchandise Share of Revenue %** (`price / (price + freight_value)`).

- **Verified Olist KPIs:**
  - Total Orders / Line Items: `98,666` orders / `112,650` line items
  - Total Revenue (`price + freight_value`): `15,843,553.24` BRL
  - Total Observed Freight Cost (`freight_value`): `2,251,909.54` BRL
  - Merchandise Value (excl. freight, `gross_margin` column = `price`): `13,591,643.70` BRL (`85.79%` of revenue)
  - Distinct Purchasing Customers / Repeat Customers: `95,420` / `2,913` (`3.05%` repeat customer rate)
- **Measured Query Latencies:**
  - `metabase/queries/executive_kpis.sql`: `495.92 ms` direct PostgreSQL; `647.27 ms` via live Metabase `/api/dataset` (`status=completed`, `1` row).
  - `metabase/queries/revenue_by_category_and_region.sql`: `261.38 ms` direct PostgreSQL; `437.10 ms` via live Metabase `/api/dataset` (`status=completed`, `216` region × category rows; top pair: `Southeast` / `watches_gifts` with `5,186` orders and `1,200,238.22` BRL revenue).

## 4. Feast Offline & Online Feature Store Verification (`src.features.build_and_materialize_features`)
- **Offline Parquet Output (`as_of_timestamp: 2018-09-03 09:06:57 UTC`):**
  - `customer_rfm_features`: `95,420` rows
  - `product_velocity_features`: `32,951` rows
- **Feast Registry, Materialization & Serving Latencies:**
  - `apply`: `0.254s`
  - `materialize` (SQLite online store): `46.11s`
  - Offline retrieval (`get_historical_features`, 3 customers): `0.604s`
  - Online serving (`get_online_features`, 3 customers + 3 products): `58.25 ms`
- **Verified Sample Lookups:**
  - Customer `8d50f5eadf50201ccdcedfb9e2ac8455`: `order_count_lifetime=16`, `recency_days=13`, `total_spend_lifetime=902.04`, `current_loyalty_tier=Platinum`, `customer_state=SP`
  - Product `aca2eb7d00ea1a7b8ebd4e68314663af`: `units_sold_lifetime=527`, `revenue_lifetime=44820.76`, `avg_margin_pct=0.8391`
