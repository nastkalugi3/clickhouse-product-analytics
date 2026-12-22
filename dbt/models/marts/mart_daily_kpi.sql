{{ config(order_by='event_date') }}

SELECT
    event_date,
    uniqExact(user_id) AS visitors,
    uniqExactIf(user_id, event_type = 'cart') AS cart_users,
    uniqExactIf(user_id, event_type = 'purchase') AS buyers,
    countIf(event_type = 'purchase' AND NOT is_repeat_purchase) AS items,
    sumIf(price, event_type = 'purchase' AND NOT is_repeat_purchase) AS revenue,
    sumIf(price, event_type = 'purchase') AS revenue_with_repeats,
    {{ ratio('buyers', 'visitors') }} AS conversion
FROM {{ ref('fct_events') }}
GROUP BY event_date
