{{ config(order_by='(month, category_code)') }}

SELECT
    toStartOfMonth(event_date) AS month,
    category_code,
    uniqExact(user_id) AS visitors,
    uniqExactIf(user_id, event_type = 'purchase') AS buyers,
    countIf(event_type = 'purchase' AND NOT is_repeat_purchase) AS items,
    toFloat64(sumIf(price, event_type = 'purchase' AND NOT is_repeat_purchase)) AS revenue,
    {{ ratio('buyers', 'visitors') }} AS conversion,
    {{ ratio('revenue', 'sum(revenue) OVER (PARTITION BY month)') }} AS revenue_share
FROM {{ ref('fct_events') }}
GROUP BY month, category_code
