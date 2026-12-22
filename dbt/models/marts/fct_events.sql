{{ config(
    materialized='incremental',
    incremental_strategy='insert_overwrite',
    partition_by='toYYYYMMDD(event_date)',
    engine='MergeTree()',
    order_by='(event_type, category_code, user_id, event_at)',
    query_settings={'max_partitions_per_insert_block': 400}
) }}

-- The limit above is raised for the full rebuild, which writes all 158 daily partitions at once.

-- One row per event. A product bought again in the same session on the same day is flagged:
-- whole baskets are re-sent minutes apart with the same items, so it looks like a repeated
-- checkout. There is no order id in the source to prove it, hence a flag and not a delete.
-- The window is one day so that a daily run gives the same result as a full rebuild.
SELECT
    event_at,
    event_date,
    event_type,
    product_id,
    category_code,
    category_group,
    brand,
    price,
    user_id,
    session_id,
    event_type = 'purchase' AND row_number() OVER (
        PARTITION BY event_date, event_type, user_id, session_id, product_id
        ORDER BY event_at
    ) > 1 AS is_repeat_purchase
FROM {{ ref('stg_events') }}
WHERE {{ day_filter('event_date') }}
