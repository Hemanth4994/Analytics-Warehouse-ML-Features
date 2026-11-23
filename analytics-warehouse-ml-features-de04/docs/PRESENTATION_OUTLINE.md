# DE-04 Final Presentation Outline (10 Minutes)

1. **Business Goal (1 min):** Unified retail analytics warehouse + ML feature platform eliminating metric drift between BI and ML.
2. **Star Schema & Type 2 SCD Design (2 min):** Walkthrough of `fact_sales`, `dim_customer` (SCD Type 2 via dbt snapshots), `dim_product`, `dim_store`, `dim_date`.
3. **Orchestration & Semantic Layer (2 min):** Dagster asset lineage (`raw_retail_tables -> dbt_star_schema -> feast_ml_features`) and reusable dbt semantic metrics.
4. **Feast Feature Store & Metabase Demo (3 min):** Offline Parquet generation, online feature serving, and executive KPI dashboard queries.
5. **Automated Test Results & Reflection (2 min):** Verified SCD Type 2 history, KPI accuracy, and production scaling recommendations.
