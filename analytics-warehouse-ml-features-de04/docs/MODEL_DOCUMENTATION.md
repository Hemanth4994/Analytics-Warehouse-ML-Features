# DE-04 Star Schema & Semantic Layer Documentation

| Model | Grain | Type | Key Columns | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `fact_sales` | 1 row per line-item sale (`sale_id`) | Fact Table | `sale_id`, `customer_sk`, `product_id`, `store_id`, `date_key`, `revenue`, `gross_margin` | Point-in-time joined sales facts aligned with customer SCD Type 2 windows. |
| `dim_customer` | 1 row per customer version (`customer_sk`) | Type 2 SCD | `customer_sk`, `customer_id`, `loyalty_tier`, `valid_from`, `valid_to`, `is_current` | Preserves historical loyalty tier and city changes via `snap_customers`. |
| `dim_product` | 1 row per SKU (`product_id`) | Dimension | `product_id`, `category`, `unit_price`, `unit_cost`, `standard_margin_pct` | Product catalog and unit economics. |
| `dim_store` | 1 row per store (`store_id`) | Dimension | `store_id`, `store_name`, `region`, `state` | Regional store hierarchy. |
| `dim_date` | 1 row per calendar day (`date_key`) | Dimension | `date_key`, `date_day`, `year_num`, `quarter_num`, `is_weekend` | Conformed calendar attributes. |

## Reusable Semantic Metrics (`sem_sales_metrics.yml`)
- **Revenue:** `SUM(revenue)`
- **Gross Margin %:** `SUM(gross_margin) / NULLIF(SUM(revenue), 0)`
- **Repeat Customer Rate:** `COUNT(customers with >=2 distinct orders) / NULLIF(COUNT(DISTINCT customer_id), 0)`
