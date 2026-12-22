{{ config(order_by='(period_type, period_start)') }}

-- Why did revenue change? revenue = visitors x conversion x items per buyer x price per item.
-- LMDI splits the change between the four factors without a residual, whatever their order:
-- effect = L(r1, r0) * ln(x1 / x0), where L is the logarithmic mean of the two revenues.
WITH events AS (
    SELECT
        *,
        arrayJoin([
            ('week', toMonday(event_date)), ('month', toStartOfMonth(event_date))
        ]) AS period
    FROM {{ ref('fct_events') }}
),

periods AS (
    SELECT
        period.1 AS period_type,
        period.2 AS period_start,
        uniqExact(event_date) AS days,
        uniqExact(user_id) AS visitors,
        uniqExactIf(user_id, event_type = 'purchase') AS buyers,
        countIf(event_type = 'purchase' AND NOT is_repeat_purchase) AS items,
        toFloat64(sumIf(price, event_type = 'purchase' AND NOT is_repeat_purchase)) AS revenue
    FROM events
    GROUP BY period_type, period_start
),

-- The export starts on a Thursday: the first week and September are cut and not compared.
complete AS (
    SELECT * FROM periods
    WHERE
        buyers > 0
        AND days = if(
            period_type = 'week', 7, toDayOfMonth(toLastDayOfMonth(period_start))
        )
),

compared AS (
    SELECT
        *,
        buyers / visitors AS conversion,
        items / buyers AS items_per_buyer,
        revenue / items AS price_per_item,
        lagInFrame(revenue) OVER w AS prev_revenue,
        lagInFrame(visitors) OVER w AS prev_visitors,
        lagInFrame(conversion) OVER w AS prev_conversion,
        lagInFrame(items_per_buyer) OVER w AS prev_items_per_buyer,
        lagInFrame(price_per_item) OVER w AS prev_price_per_item
    FROM complete
    WINDOW w AS (
        PARTITION BY period_type ORDER BY period_start
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )
)

SELECT
    period_type,
    period_start,
    visitors,
    buyers,
    items,
    revenue,
    conversion,
    items_per_buyer,
    price_per_item,
    prev_revenue,
    revenue - prev_revenue AS revenue_change,
    if(revenue = prev_revenue, revenue, revenue_change / log(revenue / prev_revenue)) AS log_mean,
    log_mean * log(visitors / prev_visitors) AS visitors_effect,
    log_mean * log(conversion / prev_conversion) AS conversion_effect,
    log_mean * log(items_per_buyer / prev_items_per_buyer) AS items_effect,
    log_mean * log(price_per_item / prev_price_per_item) AS price_mix_effect
FROM compared
WHERE prev_revenue > 0
