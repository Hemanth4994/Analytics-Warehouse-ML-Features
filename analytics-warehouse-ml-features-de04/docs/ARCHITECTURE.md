# DE-04 Architecture — Analytics Warehouse with ML Feature Platform

```mermaid
flowchart LR
    A[Olist Retail CSVs] -->|Airbyte Sync| B[(BigQuery / Snowflake: raw_retail)]
    B -->|dbt Snapshot: SCD Type 2| C[dim_customer + dim_product + dim_store + dim_date]
    B -->|dbt Star Schema| F[fact_sales]
    C --> F
    F -->|dbt Semantic Layer| S[Revenue, Margin %, Repeat Rate]
    S --> M[Metabase Executive Dashboards]
    F -->|Feast Materialization| FO[Feast Offline Parquet + Online SQLite/Redis]
    D[Dagster Assets & Cron Schedule] -.->|Orchestrates| B
    D -.->|Orchestrates| F
    D -.->|Orchestrates| FO
```

![DE-04 Architecture Diagram](architecture.png)
