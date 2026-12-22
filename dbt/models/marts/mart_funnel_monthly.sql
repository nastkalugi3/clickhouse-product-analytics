{{ config(order_by='(month, category_group)') }}

-- Grain of the funnel: one user, one session, one product. windowFunnel checks that the steps
-- happen in order (view, then cart, then purchase) within 24 hours of the view.
WITH paths AS (
    SELECT
        toStartOfMonth(min(event_date)) AS month,
        any(category_group) AS category_group,
        windowFunnel(86400)(
            event_at, event_type = 'view', event_type = 'cart', event_type = 'purchase'
        ) AS level,
        countIf(event_type = 'cart') > 0 AS has_cart,
        countIf(event_type = 'purchase') > 0 AS has_purchase
    FROM {{ ref('fct_events') }}
    GROUP BY user_id, session_id, product_id
)

SELECT
    month,
    category_group,
    countIf(level >= 1) AS viewed,
    countIf(level >= 2) AS added_to_cart,
    countIf(level >= 3) AS purchased,
    countIf(has_purchase) AS all_purchases,
    countIf(has_purchase AND NOT has_cart) AS purchases_without_cart
FROM paths
GROUP BY month, category_group
