-- The fact table must not contain the same event twice.
SELECT event_at, event_type, product_id, user_id, session_id, category_code, brand, price
FROM {{ ref('fct_events') }}
GROUP BY ALL
HAVING count() > 1
