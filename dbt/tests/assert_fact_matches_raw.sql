-- Reconciliation by day: every distinct raw event is in the fact table, nothing is added.
WITH raw_days AS (
    SELECT
        toDate(event_time) AS day,
        uniqExact(
            event_time, event_type, product_id, category_id,
            ifNull(category_code, ''), ifNull(brand, ''), price, user_id, ifNull(user_session, '')
        ) AS n
    FROM {{ source('raw', 'events') }}
    GROUP BY day
),

fact_days AS (
    SELECT event_date AS day, count() AS n FROM {{ ref('fct_events') }} GROUP BY day
)

SELECT r.day, r.n AS raw_rows, f.n AS fact_rows
FROM raw_days AS r
LEFT JOIN fact_days AS f ON r.day = f.day
WHERE r.n != f.n
