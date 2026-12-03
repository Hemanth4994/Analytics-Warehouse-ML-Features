# DE-04 Architecture — Analytics Warehouse with ML Feature Platform

```mermaid
flowchart LR
    A["Kaggle Olist CSVs (data/raw/*.csv)"] -->|Olist Loader + Airbyte Spec| B[("PostgreSQL / DuckDB / BigQuery: raw_retail")]
    B -->|dbt Snapshot: 5-pass SCD Type 2| C["snapshots.snap_customers -> dim_customer (99,075)"]
    B -->|dbt Star Schema| D["dim_product (32,951) + dim_store (3,095) + dim_date (616)"]
    C --> F["fact_sales (112,650)"]
    D --> F
    F -->|dbt Semantic Layer| S["Revenue, Margin After Freight %, Repeat Rate"]
    S -->|PostgreSQL Live Query| M["Metabase Executive Dashboards (:3000)"]
    F -->|Feast Materialization| FO["Feast Offline Parquet + Online SQLite / Redis"]
    DG["Dagster Assets & Cron Schedule"] -.->|Orchestrates| B
    DG -.->|Orchestrates| F
    DG -.->|Orchestrates| FO
```

![DE-04 Architecture Diagram](architecture.png)
