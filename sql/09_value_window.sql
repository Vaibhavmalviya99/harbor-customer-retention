-- Contribution after the activation window, two horizons.
-- Days 31-90 are observed for every 2024 signup.
-- Days 31-365 are observed only for signups through 2024-03-31
-- (31 Mar 2024 + 365 days = 31 Mar 2025, the last observable service date).

WITH completed AS (
    SELECT *
    FROM bookings
    WHERE status = 'completed'
),
windows AS (
    SELECT
        s.user_id,
        s.primary_sample,
        s.early_repeat,
        s.city,
        s.first_category,
        s.acquisition_channel,
        s.signup_date,
        coalesce(sum(c.contribution_amount) FILTER (
            WHERE c.service_date > s.signup_date + INTERVAL 30 DAY
              AND c.service_date <= s.signup_date + INTERVAL 90 DAY
        ), 0) AS contribution_d31_90,
        coalesce(sum(c.contribution_amount) FILTER (
            WHERE c.service_date > s.signup_date + INTERVAL 30 DAY
              AND c.service_date <= s.signup_date + INTERVAL 365 DAY
              AND s.signup_date <= DATE '2024-03-31'
        ), 0) AS contribution_d31_365,
        (s.signup_date <= DATE '2024-03-31') AS has_365d_followup
    FROM spine AS s
    LEFT JOIN completed AS c ON c.user_id = s.user_id
    GROUP BY
        s.user_id,
        s.primary_sample,
        s.early_repeat,
        s.city,
        s.first_category,
        s.acquisition_channel,
        s.signup_date
)
SELECT
    user_id,
    primary_sample,
    early_repeat,
    city,
    first_category,
    acquisition_channel,
    signup_date,
    has_365d_followup,
    contribution_d31_90,
    CASE WHEN has_365d_followup THEN contribution_d31_365 END AS contribution_d31_365
FROM windows
WHERE primary_sample
