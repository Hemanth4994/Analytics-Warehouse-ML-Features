{{ config(materialized='table') }}

{% if target.type == 'bigquery' %}
SELECT day AS date_day
FROM UNNEST(GENERATE_DATE_ARRAY('2016-01-01', '2026-12-31', INTERVAL 1 DAY)) AS day
{% elif target.type == 'postgres' %}
SELECT generate_series(DATE '2016-01-01', DATE '2026-12-31', INTERVAL '1 day')::date AS date_day
{% else %}
SELECT CAST(range AS DATE) AS date_day
FROM range(DATE '2016-01-01', DATE '2027-01-01', INTERVAL 1 DAY)
{% endif %}
