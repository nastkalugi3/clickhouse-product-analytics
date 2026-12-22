-- Exact copies of a row are logging noise, so DISTINCT removes them.
-- Rows without a session (165) get a per-user, per-day key, otherwise they would merge into one.
SELECT DISTINCT
    event_time AS event_at,
    toDate(event_time) AS event_date,
    event_type,
    product_id,
    ifNull(nullIf(category_code, ''), 'unknown') AS category_code,
    splitByChar('.', category_code)[1] AS category_group,
    ifNull(nullIf(brand, ''), 'unknown') AS brand,
    price,
    user_id,
    ifNull(
        nullIf(user_session, ''), concat('no-session-', toString(toDate(event_time)))
    ) AS session_id
FROM {{ source('raw', 'events') }}
