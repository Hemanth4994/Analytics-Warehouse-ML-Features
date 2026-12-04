-- Metabase Card 2: Revenue & Merchandise Value (excl. freight) by Product Category and Store Region
SELECT
    s.region,
    p.category,
    COUNT(DISTINCT f.order_id) AS orders,
    ROUND(CAST(SUM(f.revenue) AS NUMERIC), 2) AS revenue,
    ROUND(CAST(SUM(f.gross_margin) AS NUMERIC), 2) AS gross_margin
FROM analytics_marts.fact_sales f
JOIN analytics_marts.dim_product p ON f.product_id = p.product_id
JOIN analytics_marts.dim_store s ON f.store_id = s.store_id
GROUP BY 1, 2
ORDER BY revenue DESC;
