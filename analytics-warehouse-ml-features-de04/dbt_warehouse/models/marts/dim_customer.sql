-- Type 2 Slowly Changing Dimension sourced from dbt snapshot
SELECT
    dbt_scd_id AS customer_sk,
    customer_id,
    customer_name,
    city,
    state,
    zip_code_prefix,
    loyalty_tier,
    dbt_valid_from AS valid_from,
    dbt_valid_to AS valid_to,
    CASE WHEN dbt_valid_to IS NULL THEN TRUE ELSE FALSE END AS is_current
FROM {{ ref('snap_customers') }}
