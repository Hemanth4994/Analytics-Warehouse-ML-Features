SELECT
    product_id,
    product_name,
    category,
    category_pt,
    CAST(unit_price AS NUMERIC(12, 2)) AS unit_price,
    CAST(unit_cost AS NUMERIC(12, 2)) AS unit_cost,
    CAST(avg_item_price AS NUMERIC(12, 2)) AS avg_item_price,
    CAST(weight_g AS NUMERIC(12, 1)) AS weight_g,
    ROUND(
        (CAST(unit_price AS NUMERIC) - CAST(unit_cost AS NUMERIC)) / NULLIF(CAST(unit_price AS NUMERIC), 0),
        4
    ) AS merchandise_share_pct
FROM {{ source('raw_retail', 'products') }}
