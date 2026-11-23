SELECT
    product_id,
    product_name,
    category,
    CAST(unit_price AS NUMERIC) AS unit_price,
    CAST(unit_cost AS NUMERIC) AS unit_cost,
    ROUND((unit_price - unit_cost) / NULLIF(unit_price, 0), 4) AS standard_margin_pct
FROM {{ source('raw_retail', 'products') }}
