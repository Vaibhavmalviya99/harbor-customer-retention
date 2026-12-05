-- Tenure retention, in 30-day periods from the signup date.
-- Period 0 is days 0-29, period 1 is days 30-59, and so on.
-- This is the clean decay curve. It does not mix a late-month signup's
-- first booking into the next calendar month.
-- A period is kept only when every signup in that cohort has lived through it
-- by 2025-03-31.

WITH periods AS (
    SELECT unnest(range(0, 16)) AS tenure_period
),
cohorts AS (
    SELECT cohort_month, count(*) AS signups
    FROM spine
    GROUP BY cohort_month
),
-- Latest signup in the cohort determines whether the whole cohort is mature.
bounds AS (
    SELECT
        cohort_month,
        max(signup_date) AS last_signup
    FROM spine
    GROUP BY cohort_month
),
grid AS (
    SELECT
        c.cohort_month,
        c.signups,
        p.tenure_period
    FROM cohorts AS c
    JOIN bounds AS b ON c.cohort_month = b.cohort_month
    CROSS JOIN periods AS p
    WHERE b.last_signup + ((p.tenure_period + 1) * INTERVAL 30 DAY) <= DATE '2025-03-31'
),
activity AS (
    SELECT
        s.cohort_month,
        s.user_id,
        floor(date_diff('day', s.signup_date, b.service_date) / 30) AS tenure_period,
        b.gross_amount,
        b.contribution_amount
    FROM spine AS s
    JOIN bookings AS b
        ON b.user_id = s.user_id
        AND b.status = 'completed'
        AND b.service_date >= s.signup_date
        AND b.service_date <= DATE '2025-03-31'
),
rolled AS (
    SELECT
        cohort_month,
        tenure_period,
        count(DISTINCT user_id) AS retained_users,
        sum(gross_amount) AS gmv,
        sum(contribution_amount) AS contribution
    FROM activity
    WHERE tenure_period >= 0
    GROUP BY cohort_month, tenure_period
)
SELECT
    g.cohort_month,
    g.tenure_period,
    g.signups,
    coalesce(r.retained_users, 0) AS retained_users,
    coalesce(r.retained_users, 0) * 1.0 / g.signups AS logo_retention,
    coalesce(r.gmv, 0) AS gmv,
    coalesce(r.contribution, 0) AS contribution
FROM grid AS g
LEFT JOIN rolled AS r
    ON g.cohort_month = r.cohort_month
    AND g.tenure_period = r.tenure_period
ORDER BY g.cohort_month, g.tenure_period
