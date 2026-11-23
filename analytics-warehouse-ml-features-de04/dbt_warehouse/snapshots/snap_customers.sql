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
SELECT
    customer_id,
    customer_name,
    city,
    state,
    loyalty_tier,
    CAST(updated_at AS TIMESTAMP) AS updated_at
FROM {{ source('raw_retail', 'customers') }}
{% endsnapshot %}
