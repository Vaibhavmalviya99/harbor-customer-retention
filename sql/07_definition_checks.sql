-- Checks that keep the headline number honest.
--
-- 1. Overlap: in the primary sample, an early second booking must fall before
--    day 31. If it falls inside the outcome window, the churn gap is partly
--    mechanical.
-- 2. Naive cut: same contrast but with the first booking allowed through day 30.
--    Some "early repeats" then land inside days 31-90 and pull churn down
--    by definition. The naive ratio should be larger. We do not use it.
-- 3. Status trap: month-1 retention if cancelled and no-show rows are counted
--    as activity. They are not retained customers.

WITH naive AS (
    SELECT
        user_id,
        signup_date,
        days_to_first,
        days_first_to_second,
        second_service_date,
        early_repeat,
        churned_90d,
        (
            days_to_first <= 30
            AND early_repeat
            AND second_service_date > signup_date + INTERVAL 30 DAY
        ) AS second_falls_in_outcome
    FROM spine
    WHERE days_to_first <= 30
),
primary_overlap AS (
    SELECT
        count(*) AS primary_users,
        sum(
            CASE
                WHEN early_repeat AND second_service_date > signup_date + INTERVAL 30 DAY THEN 1
                ELSE 0
            END
        ) AS early_repeats_inside_outcome
    FROM spine
    WHERE primary_sample
),
naive_rates AS (
    SELECT
        count(*) AS naive_users,
        sum(second_falls_in_outcome::INT) AS overlap_users,
        avg(CASE WHEN early_repeat THEN churned_90d::INT END) AS churn_early,
        avg(CASE WHEN NOT early_repeat THEN churned_90d::INT END) AS churn_not_early
    FROM naive
),
calendar_m1 AS (
    SELECT
        s.user_id,
        max(CASE WHEN b.status = 'completed' THEN 1 ELSE 0 END) AS completed_active,
        max(CASE WHEN b.booking_id IS NOT NULL THEN 1 ELSE 0 END) AS any_status_active
    FROM spine AS s
    LEFT JOIN bookings AS b
        ON b.user_id = s.user_id
        AND date_trunc('month', b.service_date)::DATE
            = s.cohort_month + INTERVAL 1 MONTH
        AND b.service_date < DATE '2025-04-01'
    -- December's month 1 is January 2025, which is fully observed.
    WHERE s.cohort_month <= DATE '2024-12-01'
    GROUP BY s.user_id
)
SELECT
    'primary_overlap' AS check_name,
    primary_users AS n,
    early_repeats_inside_outcome AS flagged,
    NULL::DOUBLE AS rate_a,
    NULL::DOUBLE AS rate_b
FROM primary_overlap
UNION ALL
SELECT
    'naive_day30_contrast',
    naive_users,
    overlap_users,
    churn_early,
    churn_not_early
FROM naive_rates
UNION ALL
SELECT
    'month1_status_trap',
    count(*),
    NULL,
    avg(completed_active),
    avg(any_status_active)
FROM calendar_m1
