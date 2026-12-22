{{ config(order_by='(cohort_month, months_since_first)') }}

-- Cohort = month of the first purchase seen in the data. The export starts on 24 Sep 2020,
-- so early cohorts include people who had bought before that.
WITH purchases AS (
    SELECT DISTINCT user_id, toStartOfMonth(event_date) AS month
    FROM {{ ref('fct_events') }}
    WHERE event_type = 'purchase'
),

first_purchase AS (
    SELECT user_id, min(month) AS cohort_month
    FROM purchases
    GROUP BY user_id
)

SELECT
    f.cohort_month AS cohort_month,
    dateDiff('month', f.cohort_month, p.month) AS months_since_first,
    count() AS buyers,
    max(buyers) OVER (PARTITION BY cohort_month) AS cohort_size,
    buyers / cohort_size AS retention
FROM purchases AS p
INNER JOIN first_purchase AS f ON p.user_id = f.user_id
GROUP BY cohort_month, months_since_first
