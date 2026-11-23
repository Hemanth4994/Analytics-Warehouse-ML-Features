SELECT
    s.sale_id,
    s.order_id,
    c.customer_sk,
    s.customer_id,
    s.product_id,
    s.store_id,
    CAST(FORMAT_DATE('%Y%m%d', DATE(s.sale_date)) AS INT64) AS date_key,
    DATE(s.sale_date) AS sale_date,
    CAST(s.sale_timestamp AS TIMESTAMP) AS sale_timestamp,
    s.quantity,
    s.unit_price,
    s.discount_rate,
    s.revenue,
    s.cost,
    s.gross_margin
FROM {{ source('raw_retail', 'sales') }} s
LEFT JOIN {{ ref('dim_customer') }} c
    ON s.customer_id = c.customer_id
    AND CAST(s.sale_timestamp AS TIMESTAMP) >= c.valid_from
    AND (CAST(s.sale_timestamp AS TIMESTAMP) < c.valid_to OR c.valid_to IS NULL)
