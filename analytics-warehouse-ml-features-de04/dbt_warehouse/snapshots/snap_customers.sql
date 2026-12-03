{% snapshot snap_customers %}
{{
    config(
        target_schema='snapshots',
        unique_key='customer_id',
        strategy='timestamp',
        updated_at='updated_at',
        invalidate_hard_deletes=True
    )
}}
WITH ordered_versions AS (
    SELECT
        customer_id,
        customer_name,
        city,
        state,
        zip_code_prefix,
        loyalty_tier,
        CAST(updated_at AS TIMESTAMP) AS updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY CAST(updated_at AS TIMESTAMP) ASC
        ) AS version_seq
    FROM {{ source('raw_retail', 'customers') }}
),
capped AS (
    SELECT
        customer_id,
        customer_name,
        city,
        state,
        zip_code_prefix,
        loyalty_tier,
        updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY version_seq DESC
        ) AS rn
    FROM ordered_versions
    WHERE version_seq <= {{ var('scd_pass', 999) }}
)
SELECT
    customer_id,
    customer_name,
    city,
    state,
    zip_code_prefix,
    loyalty_tier,
    updated_at
FROM capped
WHERE rn = 1
{% endsnapshot %}
