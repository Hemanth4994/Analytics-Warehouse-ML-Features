WITH distinct_dates AS (
    SELECT DISTINCT CAST(sale_date AS DATE) AS date_day
    FROM {{ source('raw_retail', 'sales') }}
)
SELECT
    {% if target.type == 'bigquery' %}
    CAST(FORMAT_DATE('%Y%m%d', date_day) AS INT64) AS date_key,
    date_day,
    EXTRACT(YEAR FROM date_day) AS year_num,
    EXTRACT(QUARTER FROM date_day) AS quarter_num,
    EXTRACT(MONTH FROM date_day) AS month_num,
    EXTRACT(DAYOFWEEK FROM date_day) AS day_of_week,
    CASE WHEN EXTRACT(DAYOFWEEK FROM date_day) IN (1, 7) THEN TRUE ELSE FALSE END AS is_weekend
    {% elif target.type == 'postgres' %}
    CAST(TO_CHAR(date_day, 'YYYYMMDD') AS INTEGER) AS date_key,
    date_day,
    CAST(EXTRACT(YEAR FROM date_day) AS INTEGER) AS year_num,
    CAST(EXTRACT(QUARTER FROM date_day) AS INTEGER) AS quarter_num,
    CAST(EXTRACT(MONTH FROM date_day) AS INTEGER) AS month_num,
    CAST(EXTRACT(DOW FROM date_day) AS INTEGER) + 1 AS day_of_week,
    CASE WHEN EXTRACT(DOW FROM date_day) IN (0, 6) THEN TRUE ELSE FALSE END AS is_weekend
    {% else %}
    CAST(STRFTIME(date_day, '%Y%m%d') AS INTEGER) AS date_key,
    date_day,
    CAST(EXTRACT(YEAR FROM date_day) AS INTEGER) AS year_num,
    CAST(EXTRACT(QUARTER FROM date_day) AS INTEGER) AS quarter_num,
    CAST(EXTRACT(MONTH FROM date_day) AS INTEGER) AS month_num,
    CAST(EXTRACT(DAYOFWEEK FROM date_day) AS INTEGER) + 1 AS day_of_week,
    CASE WHEN EXTRACT(DAYOFWEEK FROM date_day) IN (0, 6) THEN TRUE ELSE FALSE END AS is_weekend
    {% endif %}
FROM distinct_dates
