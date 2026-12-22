-- Two marts that count revenue separately must agree for every month.
SELECT d.month, d.revenue AS daily, c.revenue AS by_category
FROM (
    SELECT toStartOfMonth(event_date) AS month, toFloat64(sum(revenue)) AS revenue
    FROM {{ ref('mart_daily_kpi') }}
    GROUP BY month
) AS d
FULL JOIN (
    SELECT month, sum(revenue) AS revenue FROM {{ ref('mart_category_monthly') }} GROUP BY month
) AS c ON d.month = c.month
WHERE abs(d.revenue - c.revenue) > 0.01
