{{ config(order_by='(metric, event_date)') }}

-- A day is compared with the median of the same weekday in the previous four weeks.
-- The deviation is scaled by how noisy the metric was over the previous 28 days (median
-- absolute deviation, which one bad day cannot inflate). Alert: 3 robust sigmas AND 15%.
-- Only past days are used, so the alert is what the team would have seen that morning.
WITH long AS (
    SELECT
        event_date,
        pair.1 AS metric,
        pair.2 AS value
    FROM {{ ref('mart_daily_kpi') }}
    ARRAY JOIN [
        ('visitors', toFloat64(visitors)),
        ('conversion', toFloat64(conversion)),
        ('revenue', toFloat64(revenue))
    ] AS pair
),

with_baseline AS (
    SELECT
        *,
        groupArray(value) OVER (
            PARTITION BY metric, toDayOfWeek(event_date) ORDER BY event_date
            ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING
        ) AS same_weekdays
    FROM long
),

deviations AS (
    SELECT
        event_date,
        metric,
        value,
        arrayReduce('median', same_weekdays) AS baseline,
        log(value / baseline) AS deviation
    FROM with_baseline
    WHERE length(same_weekdays) = 4 AND value > 0
),

with_noise AS (
    SELECT
        *,
        groupArray(deviation) OVER (
            PARTITION BY metric ORDER BY event_date ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING
        ) AS history,
        1.4826 * arrayReduce(
            'median', arrayMap(x -> abs(x - arrayReduce('median', history)), history)
        ) AS noise
    FROM deviations
)

SELECT
    event_date,
    metric,
    value,
    baseline,
    100 * (value / baseline - 1) AS change_pct,
    deviation / noise AS z_score,
    abs(z_score) > 3 AND abs(change_pct) > 15 AS is_alert
FROM with_noise
WHERE length(history) = 28 AND noise > 0
