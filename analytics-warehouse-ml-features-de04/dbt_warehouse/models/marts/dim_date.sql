WITH distinct_dates AS (
    SELECT DISTINCT DATE(sale_date) AS date_day
    FROM {{ source('raw_retail', 'sales') }}
)
SELECT
    CAST(FORMAT_DATE('%Y%m%d', date_day) AS INT64) AS date_key,
    date_day,
    EXTRACT(YEAR FROM date_day) AS year_num,
    EXTRACT(QUARTER FROM date_day) AS quarter_num,
    EXTRACT(MONTH FROM date_day) AS month_num,
    EXTRACT(DAYOFWEEK FROM date_day) AS day_of_week,
    CASE WHEN EXTRACT(DAYOFWEEK FROM date_day) IN (1, 7) THEN TRUE ELSE FALSE END AS is_weekend
FROM distinct_dates
