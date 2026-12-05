-- Base rates for the day-10 program, among customers whose first completed
-- job was on day 0-10.
-- eligible_day10: still no second completed job 10 days after the first.
-- natural_late: those eligible customers who booked anyway on days 11-14.
-- That rate is what a credit would pay for even with no incremental effect.
-- Cadence categories are the ones where a second visit inside two weeks is
-- a plausible product behavior. Episodic categories are reported separately.

WITH base AS (
    SELECT
        *,
        first_category IN ('cleaning', 'beauty', 'tutoring') AS cadence
    FROM spine
    WHERE primary_sample
)
SELECT
    CASE WHEN cadence THEN 'cadence' ELSE 'episodic' END AS category_group,
    city = 'Phoenix' AS phoenix,
    count(*) AS fast_starters,
    sum(eligible_day10::INT) AS eligible_day10,
    sum(
        CASE
            WHEN eligible_day10 AND early_repeat THEN 1
            ELSE 0
        END
    ) AS natural_late_converters,
    sum(early_repeat::INT) AS early_repeat_users
FROM base
GROUP BY category_group, phoenix
ORDER BY category_group, phoenix
