-- Metabase Card 1: Executive Revenue, Gross Margin %, and Repeat Customer Rate
WITH customer_orders AS (
    SELECT customer_id, COUNT(DISTINCT order_id) AS order_cnt
    FROM analytics_marts.fact_sales
    GROUP BY customer_id
)
SELECT
    ROUND(SUM(f.revenue), 2) AS total_revenue,
    ROUND(SUM(f.gross_margin), 2) AS total_gross_margin,
    ROUND(SUM(f.gross_margin) / NULLIF(SUM(f.revenue), 0) * 100, 2) AS gross_margin_pct,
    (SELECT ROUND(COUNTIF(order_cnt >= 2) / NULLIF(COUNT(*), 0) * 100, 2) FROM customer_orders) AS repeat_customer_rate_pct
FROM analytics_marts.fact_sales f;
