-- Calendar-month logo and contribution retention.
-- A cell is mature only when the whole calendar month has ended before the
-- snapshot (2025-04-01). Immature cells are omitted, not filled with zero.
-- Retention is unconditional: retained users divided by signups in the cohort,
-- not by users who booked in month 0.

WITH months AS (
    SELECT unnest(range(0, 16)) AS month_index
),
cohorts AS (
    SELECT
        cohort_month,
        count(*) AS signups
    FROM spine
    GROUP BY cohort_month
),
grid AS (
    SELECT
        c.cohort_month,
        c.signups,
        m.month_index
    FROM cohorts AS c
    CROSS JOIN months AS m
    WHERE c.cohort_month + ((m.month_index + 1) * INTERVAL 1 MONTH) <= DATE '2025-04-01'
),
activity AS (
    SELECT
        s.cohort_month,
        s.user_id,
        date_diff(
            'month',
            s.cohort_month,
            date_trunc('month', b.service_date)::DATE
        ) AS month_index,
        b.gross_amount,
        b.contribution_amount
    FROM spine AS s
    JOIN bookings AS b
        ON b.user_id = s.user_id
        AND b.status = 'completed'
        AND b.service_date >= s.signup_date
        AND b.service_date < DATE '2025-04-01'
),
rolled AS (
    SELECT
        cohort_month,
        month_index,
        count(DISTINCT user_id) AS retained_users,
        sum(gross_amount) AS gmv,
        sum(contribution_amount) AS contribution
    FROM activity
    WHERE month_index >= 0
    GROUP BY cohort_month, month_index
)
SELECT
    g.cohort_month,
    g.month_index,
    g.signups,
    coalesce(r.retained_users, 0) AS retained_users,
    coalesce(r.retained_users, 0) * 1.0 / g.signups AS logo_retention,
    coalesce(r.gmv, 0) AS gmv,
    coalesce(r.contribution, 0) AS contribution
FROM grid AS g
LEFT JOIN rolled AS r
    ON g.cohort_month = r.cohort_month
    AND g.month_index = r.month_index
ORDER BY g.cohort_month, g.month_index
