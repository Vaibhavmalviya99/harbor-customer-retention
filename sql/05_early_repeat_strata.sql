-- Early-repeat contrast inside the primary sample, overall and by stratum.
-- Used for the risk ratio, the risk difference, and direct standardization.
-- Contribution is Harbor take minus promo it funded, summed over days 31-90.

WITH primary_users AS (
    SELECT
        *,
        CASE WHEN early_repeat THEN 'early_repeat' ELSE 'no_early_repeat' END AS repeat_group
    FROM spine
    WHERE primary_sample
)
SELECT
    'overall' AS stratum_family,
    'all' AS stratum,
    repeat_group,
    count(*) AS users,
    sum(churned_90d::INT) AS churned_users,
    avg(churned_90d::INT) AS churn_rate,
    avg(contribution_d31_90) AS avg_contribution_d31_90,
    avg(completed_d31_90) AS avg_jobs_d31_90
FROM primary_users
GROUP BY repeat_group
UNION ALL
SELECT
    'channel',
    acquisition_channel,
    repeat_group,
    count(*),
    sum(churned_90d::INT),
    avg(churned_90d::INT),
    avg(contribution_d31_90),
    avg(completed_d31_90)
FROM primary_users
GROUP BY acquisition_channel, repeat_group
UNION ALL
SELECT
    'city',
    city,
    repeat_group,
    count(*),
    sum(churned_90d::INT),
    avg(churned_90d::INT),
    avg(contribution_d31_90),
    avg(completed_d31_90)
FROM primary_users
GROUP BY city, repeat_group
UNION ALL
SELECT
    'category',
    first_category,
    repeat_group,
    count(*),
    sum(churned_90d::INT),
    avg(churned_90d::INT),
    avg(contribution_d31_90),
    avg(completed_d31_90)
FROM primary_users
GROUP BY first_category, repeat_group
UNION ALL
SELECT
    'channel_city_category',
    acquisition_channel || ' | ' || city || ' | ' || first_category,
    repeat_group,
    count(*),
    sum(churned_90d::INT),
    avg(churned_90d::INT),
    avg(contribution_d31_90),
    avg(completed_d31_90)
FROM primary_users
GROUP BY acquisition_channel, city, first_category, repeat_group
ORDER BY stratum_family, stratum, repeat_group
