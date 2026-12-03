# Individual Reflection — DE-04 (Analytics Warehouse with ML Feature Platform)

## Key Technical Learnings
- **Point-in-Time Type 2 SCD Joins:** Joining `fact_sales` to `dim_customer` using `valid_from` / `valid_to` ranges ensures historical sales stay attributed to the customer's loyalty tier at the time of purchase rather than silently rewriting history.
- **Single Source of Truth for BI & ML:** Defining `revenue`, `gross_margin_pct`, and `repeat_customer_rate` in the semantic layer while feeding Feast from the same conformed warehouse tables prevents training-serving skew and BI discrepancies.
- **Asset-Centric Orchestration:** Modeling ingestion, dbt transformations, and Feast materialization as Dagster software-defined assets makes dependencies explicit and easier to backfill than task-only pipelines.
