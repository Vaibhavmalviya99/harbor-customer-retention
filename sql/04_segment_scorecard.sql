-- 90-day churn by pre-declared segment, inside the primary sample:
-- first completed booking on or before day 10, so the day-14 repeat window
-- ends before the outcome window starts.
--
-- The activation block is a different denominator (all signups) and is
-- stacked below with segment_family = 'activation'. Do not average the two.

WITH primary_segments AS (
    SELECT * FROM spine WHERE primary_sample
),
scored AS (
    SELECT 'early_repeat' AS segment_family,
        CASE WHEN early_repeat THEN 'second booking within 14 days' ELSE 'no second booking within 14 days' END AS segment,
        churned_90d
    FROM primary_segments
    UNION ALL
    SELECT 'bookings_in_30d',
        CASE
            WHEN completed_in_30d <= 1 THEN '1 completed booking in 30 days'
            ELSE '2 or more completed bookings in 30 days'
        END,
        churned_90d
    FROM primary_segments
    UNION ALL
    SELECT 'city', city, churned_90d FROM primary_segments
    UNION ALL
    SELECT 'acquisition_channel', acquisition_channel, churned_90d FROM primary_segments
    UNION ALL
    SELECT 'first_category', first_category, churned_90d FROM primary_segments
    UNION ALL
    SELECT 'first_payment_method', first_payment_method, churned_90d FROM primary_segments
    UNION ALL
    SELECT 'first_booking_promo',
        CASE WHEN first_promo_amount > 0 THEN 'promo on first booking' ELSE 'no promo on first booking' END,
        churned_90d
    FROM primary_segments
    UNION ALL
    SELECT 'signup_device', signup_device, churned_90d FROM primary_segments
)
SELECT
    segment_family,
    segment,
    count(*) AS users,
    sum(churned_90d::INT) AS churned_users,
    avg(churned_90d::INT) AS churn_rate
FROM scored
GROUP BY segment_family, segment
UNION ALL
SELECT
    'activation' AS segment_family,
    'all signups' AS segment,
    count(*) AS users,
    sum((NOT activated_30d)::INT) AS churned_users,
    avg((NOT activated_30d)::INT) AS churn_rate
FROM spine
UNION ALL
SELECT
    'activation_by_city',
    city,
    count(*),
    sum((NOT activated_30d)::INT),
    avg((NOT activated_30d)::INT)
FROM spine
GROUP BY city
UNION ALL
SELECT
    'activation_by_channel',
    acquisition_channel,
    count(*),
    sum((NOT activated_30d)::INT),
    avg((NOT activated_30d)::INT)
FROM spine
GROUP BY acquisition_channel
ORDER BY segment_family, churn_rate DESC
