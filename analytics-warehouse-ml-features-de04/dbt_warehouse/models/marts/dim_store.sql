SELECT
    store_id,
    store_name,
    region,
    state
FROM {{ source('raw_retail', 'stores') }}
