SELECT
    store_id,
    store_name,
    region,
    state,
    city,
    zip_code_prefix
FROM {{ source('raw_retail', 'stores') }}
