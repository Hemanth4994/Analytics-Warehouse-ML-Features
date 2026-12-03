-- Metabase Card 1: Executive Revenue, Net Merchandise Margin After Freight %, and Repeat Customer Rate
WITH customer_orders AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id) AS order_cnt
    FROM analytics_marts.fact_sales
    GROUP BY customer_id
)
SELECT
    COUNT(DISTINCT f.order_id) AS total_orders,
    COUNT(*) AS total_line_items,
    ROUND(CAST(SUM(f.revenue) AS NUMERIC), 2) AS total_revenue,
    ROUND(CAST(SUM(f.cost) AS NUMERIC), 2) AS total_freight_cost,
    ROUND(CAST(SUM(f.gross_margin) AS NUMERIC), 2) AS total_gross_margin,
    ROUND(
        CAST(SUM(f.gross_margin) AS NUMERIC) * 100.0 / NULLIF(CAST(SUM(f.revenue) AS NUMERIC), 0),
        2
    ) AS gross_margin_pct,
    (
        SELECT ROUND(
            SUM(CASE WHEN order_cnt >= 2 THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0),
            2
        )
        FROM customer_orders
    ) AS repeat_customer_rate_pct
FROM analytics_marts.fact_sales f;
