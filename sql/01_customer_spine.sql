-- One row per 2024 signup.
-- Window functions assign booking order. The 90-day outcome is days 31-90
-- after signup, so it does not share bookings with a second visit that
-- happens within 14 days of a first visit completed by day 10.
--
-- Churn here means "no completed booking in days 31-90." It is a meaningful
-- rate only inside a declared denominator (see primary_sample). Never-booked
-- users are true on churned_90d and must not be dumped into that rate.

WITH completed AS (
    SELECT *
    FROM bookings
    WHERE status = 'completed'
),
sequenced AS (
    SELECT
        user_id,
        booking_id,
        service_date,
        category,
        payment_method,
        promo_amount,
        gross_amount,
        contribution_amount,
        row_number() OVER (
            PARTITION BY user_id
            ORDER BY service_date, booking_id
        ) AS booking_n
    FROM completed
),
first_booking AS (
    SELECT * FROM sequenced WHERE booking_n = 1
),
second_booking AS (
    SELECT * FROM sequenced WHERE booking_n = 2
),
activity AS (
    SELECT
        u.user_id,
        count(c.booking_id) FILTER (
            WHERE c.service_date <= u.signup_date + INTERVAL 30 DAY
        ) AS completed_in_30d,
        count(c.booking_id) FILTER (
            WHERE c.service_date > u.signup_date + INTERVAL 30 DAY
              AND c.service_date <= u.signup_date + INTERVAL 90 DAY
        ) AS completed_d31_90,
        coalesce(sum(c.contribution_amount) FILTER (
            WHERE c.service_date > u.signup_date + INTERVAL 30 DAY
              AND c.service_date <= u.signup_date + INTERVAL 90 DAY
        ), 0) AS contribution_d31_90,
        coalesce(sum(c.gross_amount) FILTER (
            WHERE c.service_date > u.signup_date + INTERVAL 30 DAY
              AND c.service_date <= u.signup_date + INTERVAL 90 DAY
        ), 0) AS gmv_d31_90
    FROM users AS u
    LEFT JOIN completed AS c ON c.user_id = u.user_id
    GROUP BY u.user_id
)
SELECT
    u.user_id,
    u.signup_date,
    date_trunc('month', u.signup_date)::DATE AS cohort_month,
    u.city,
    u.acquisition_channel,
    u.signup_device,
    f.service_date AS first_service_date,
    f.category AS first_category,
    f.payment_method AS first_payment_method,
    coalesce(f.promo_amount, 0) AS first_promo_amount,
    date_diff('day', u.signup_date, f.service_date) AS days_to_first,
    s.service_date AS second_service_date,
    date_diff('day', f.service_date, s.service_date) AS days_first_to_second,
    coalesce(a.completed_in_30d, 0) AS completed_in_30d,
    coalesce(a.completed_d31_90, 0) AS completed_d31_90,
    coalesce(a.contribution_d31_90, 0) AS contribution_d31_90,
    coalesce(a.gmv_d31_90, 0) AS gmv_d31_90,
    (
        f.user_id IS NOT NULL
        AND date_diff('day', u.signup_date, f.service_date) <= 30
    ) AS activated_30d,
    (
        f.user_id IS NOT NULL
        AND date_diff('day', u.signup_date, f.service_date) <= 10
    ) AS primary_sample,
    (
        f.user_id IS NOT NULL
        AND s.user_id IS NOT NULL
        AND date_diff('day', f.service_date, s.service_date) <= 14
    ) AS early_repeat,
    (
        f.user_id IS NOT NULL
        AND date_diff('day', u.signup_date, f.service_date) <= 10
        AND (
            s.user_id IS NULL
            OR date_diff('day', f.service_date, s.service_date) > 10
        )
    ) AS eligible_day10,
    (coalesce(a.completed_d31_90, 0) = 0) AS churned_90d
FROM users AS u
LEFT JOIN first_booking AS f ON u.user_id = f.user_id
LEFT JOIN second_booking AS s ON u.user_id = s.user_id
LEFT JOIN activity AS a ON u.user_id = a.user_id
