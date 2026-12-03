WITH customer_orders AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id) AS lifetime_orders
    FROM {{ source('raw_retail', 'sales') }}
    GROUP BY customer_id
)
SELECT
    s.sale_id,
    s.order_id,
    c.customer_sk,
    s.customer_id,
    s.product_id,
    s.store_id,
    s.order_status,
    CASE WHEN co.lifetime_orders >= 2 THEN TRUE ELSE FALSE END AS is_repeat_customer,
    {% if target.type == 'bigquery' %}
    CAST(FORMAT_DATE('%Y%m%d', DATE(s.sale_date)) AS INT64) AS date_key,
    {% elif target.type == 'postgres' %}
    CAST(TO_CHAR(CAST(s.sale_date AS DATE), 'YYYYMMDD') AS INTEGER) AS date_key,
    {% else %}
    CAST(STRFTIME(CAST(s.sale_date AS DATE), '%Y%m%d') AS INTEGER) AS date_key,
    {% endif %}
    CAST(s.sale_date AS DATE) AS sale_date,
    CAST(s.sale_timestamp AS TIMESTAMP) AS sale_timestamp,
    s.quantity,
    s.unit_price,
    s.freight_value,
    s.discount_rate,
    s.revenue,
    s.cost,
    s.gross_margin
FROM {{ source('raw_retail', 'sales') }} s
LEFT JOIN customer_orders co
    ON s.customer_id = co.customer_id
LEFT JOIN {{ ref('dim_customer') }} c
    ON s.customer_id = c.customer_id
    AND CAST(s.sale_timestamp AS TIMESTAMP) >= c.valid_from
    AND (CAST(s.sale_timestamp AS TIMESTAMP) < c.valid_to OR c.valid_to IS NULL)
