# DE-04 Star Schema & Semantic Layer Documentation

## Warehouse Star Schema (`analytics_marts` + `snapshots`)

| Model | Verified Olist Rows | Grain | Type | Key Columns | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `fact_sales` | `112,650` (`98,666` orders) | 1 row per line-item (`order_id` + `order_item_id`) | Fact Table | `sale_id`, `customer_sk`, `product_id`, `store_id`, `date_key`, `revenue`, `cost`, `gross_margin` | Point-in-time joined sales facts aligned with customer SCD Type 2 windows (`3,639` historical + `109,011` current line items). |
| `dim_customer` | `99,075` (`96,096` current + `2,979` historical) | 1 row per customer version (`customer_sk`) | Type 2 SCD (`snap_customers`) | `customer_sk`, `customer_id`, `city`, `state`, `zip_code_prefix`, `loyalty_tier`, `valid_from`, `valid_to`, `is_current` | Preserves chronological city/state/zip relocations and order-count loyalty tier upgrades (`Bronze`→`Silver`→`Gold`→`Platinum`) grouped by `customer_unique_id` across 5 `dbt snapshot` passes. |
| `dim_product` | `32,951` | 1 row per SKU (`product_id`) | Dimension | `product_id`, `category`, `category_pt`, `unit_price`, `unit_cost`, `avg_item_price`, `merchandise_share_pct` | Product catalog with Portuguese→English category translations (`uncategorized` for 610 null SKUs) and observed mean price vs. freight share (`merchandise_share_pct` = `avg_item_price / unit_price`). |
| `dim_store` | `3,095` | 1 row per Olist seller (`store_id`) | Dimension | `store_id`, `store_name`, `region`, `state`, `city`, `zip_code_prefix` | Seller fulfillment hierarchy mapped across Brazilian states and 5 macro-regions. |
| `dim_date` | `616` | 1 row per active purchase day (`date_key`) | Dimension | `date_key`, `date_day`, `year_num`, `quarter_num`, `month_num`, `day_of_week`, `is_weekend` | Conformed calendar attributes across `2016-09-04` to `2018-09-03`. |
| `metricflow_time_spine` | `4,018` | 1 row per calendar day (`2016-01-01`..`2026-12-31`) | Semantic Time Spine | `date_day` | Daily calendar spine required by dbt MetricFlow semantic layer. |

## Honest Olist Freight & Merchandise Value Accounting
> [!NOTE]
> The Kaggle Brazilian E-Commerce (Olist) dataset provides observed customer item `price` and `freight_value`, and does **not** include wholesale supplier COGS. Rather than fabricating wholesale cost ratios, all financial columns map strictly to observed Olist columns (keeping legacy schema names `gross_margin` and `gross_margin_pct` for backward compatibility):
> - **`revenue` (`15,843,553.24` BRL):** Total billed checkout amount per line item (`price + freight_value`).
> - **`cost` (`2,251,909.54` BRL):** Observed fulfillment / shipping cost (`freight_value`).
> - **`gross_margin` (`13,591,643.70` BRL):** **Merchandise Value (excl. freight)** — the item `price` total (`revenue - cost`).
> - **`gross_margin_pct` (`85.79%`):** **Merchandise Share of Revenue %** (`SUM(price) / SUM(price + freight_value)`).

## Type 2 SCD & Same-Timestamp Checkout Handling
- Olist has no customer change feed, so SCD2 history is derived from city, zip, state, and order-count tier across chronological orders (`customer_unique_id` identifies `96,096` persistent individuals; `2,997` repeat customers).
- Multi-seller split checkouts sharing an identical `order_purchase_timestamp` (`290` timestamp pairs / `582` rows, verified `0` intra-second city/state/zip differences) are coalesced at `(customer_unique_id, order_purchase_timestamp)` so `updated_at` is strictly monotonic per customer and half-open joins (`valid_from <= sale_timestamp < valid_to`) match `100%` of `112,650` sales rows with zero null or duplicate `customer_sk` keys.
- `dbt_warehouse/snapshots/snap_customers.sql` is replayed in passes (`scd_pass` `1..5`) across `2,740` multi-version customers (`max 5` versions) and rebuilt on every run.

## Reusable Semantic Metrics (`sem_sales_metrics.yml`) & Feast Features (`feature_repo/features.py`)
- **`revenue`:** `SUM(revenue)`
- **`gross_margin` (label: `"Merchandise Value (excl. freight)"`):** `SUM(gross_margin)` (item `price` total)
- **`gross_margin_pct` (label: `"Merchandise Share of Revenue %"`):** `SUM(gross_margin) / NULLIF(SUM(revenue), 0)`
- **`repeat_customer_rate`:** `COUNT(DISTINCT CASE WHEN is_repeat_customer THEN customer_id END) / NULLIF(COUNT(DISTINCT customer_id), 0)`
- **Feast `customer_rfm_features` (`95,420` rows):** `recency_days`, `order_count_30d`, `order_count_lifetime`, `total_spend_30d`, `total_spend_lifetime`, `avg_order_value`, `is_repeat_customer`, `current_loyalty_tier`, `customer_state` (trailing-30d window `[as_of_ts - 30d, as_of_ts]` + lifetime RFM).
- **Feast `product_velocity_features` (`32,951` rows):** `units_sold_30d`, `units_sold_lifetime`, `revenue_30d`, `revenue_lifetime`, `avg_margin_pct` (product merchandise share of revenue), `avg_unit_price`.
