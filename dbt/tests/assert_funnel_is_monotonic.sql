-- Nobody reaches a later step without the earlier one, and shares stay within 0..1.
SELECT month, category_group FROM {{ ref('mart_funnel_monthly') }}
WHERE added_to_cart > viewed OR purchased > added_to_cart OR purchased > all_purchases
