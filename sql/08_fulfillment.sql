-- Supply proxies. Harbor has no match-time or unfilled-request table, so the
-- first booking attempt is the best observation we have.
-- had_attempt is any row in bookings. completed_30d is a completed job in the
-- first 30 days. fail_rate is the share of first attempts that did not complete.

WITH first_event AS (
    SELECT
        user_id,
        status,
        service_date,
        row_number() OVER (
            PARTITION BY user_id
            ORDER BY service_date, booking_id
        ) AS event_n
    FROM bookings
),
first_only AS (
    SELECT * FROM first_event WHERE event_n = 1
)
SELECT
    u.city,
    count(*) AS signups,
    count(f.user_id) AS first_attempts,
    count(f.user_id) * 1.0 / count(*) AS attempt_rate,
    avg(
        CASE
            WHEN f.user_id IS NULL THEN NULL
            WHEN f.status = 'completed' THEN 1.0
            ELSE 0.0
        END
    ) AS first_attempt_complete_rate,
    avg((s.activated_30d)::INT) AS activation_rate_30d,
    median(
        CASE
            WHEN s.days_to_first IS NOT NULL THEN s.days_to_first
        END
    ) AS median_days_to_first_completed
FROM users AS u
LEFT JOIN first_only AS f ON u.user_id = f.user_id
JOIN spine AS s ON u.user_id = s.user_id
GROUP BY u.city
ORDER BY activation_rate_30d
