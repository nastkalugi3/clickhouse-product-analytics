-- The four effects must add up to the actual change of revenue.
SELECT *
FROM {{ ref('mart_period_drivers') }}
WHERE abs(
    visitors_effect + conversion_effect + items_effect + price_mix_effect - revenue_change
) > 0.01
