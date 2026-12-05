-- 05 Cohort retention: of the people who signed up in a given week, what share is still ordering
-- N weeks later? Only weeks that are fully inside the data window are counted, so recent cohorts
-- are not unfairly shown as "lost".

-- name: cohort_retention
WITH params AS (SELECT '2026-11-30 23:59:59' AS data_end),
cohorts AS (
  SELECT cohort_week, COUNT(*) AS cohort_size FROM users GROUP BY cohort_week
),
weeks(n) AS (
  SELECT 0 UNION ALL SELECT n + 1 FROM weeks WHERE n < 12
),
order_weeks AS (
  SELECT DISTINCT o.user_id, u.cohort_week, o.days_since_signup / 7 AS week_n
  FROM orders o JOIN users u USING (user_id)
)
SELECT c.cohort_week, c.cohort_size, w.n AS week_n,
       ROUND(100.0 * COUNT(ow.user_id) / c.cohort_size, 1) AS retention_pct
FROM cohorts c
CROSS JOIN weeks w
LEFT JOIN order_weeks ow ON ow.cohort_week = c.cohort_week AND ow.week_n = w.n
WHERE DATE(c.cohort_week, '+' || (7 * (w.n + 1) + 6) || ' days') <= (SELECT DATE(data_end) FROM params)
GROUP BY c.cohort_week, w.n
ORDER BY c.cohort_week, w.n;

-- name: retention_by_channel
-- Week 4 and week 8 order retention by signup channel (only users with 9+ weeks of data).
WITH eligible AS (
  SELECT * FROM users WHERE DATE(signup_at, '+63 days') <= '2026-11-30'
),
flags AS (
  SELECT e.user_id, e.signup_channel,
         MAX(o.days_since_signup / 7 = 4) AS ordered_w4,
         MAX(o.days_since_signup / 7 = 8) AS ordered_w8
  FROM eligible e LEFT JOIN orders o USING (user_id)
  GROUP BY e.user_id, e.signup_channel
)
SELECT signup_channel,
       COUNT(*) AS users,
       ROUND(100.0 * SUM(COALESCE(ordered_w4, 0)) / COUNT(*), 1) AS week4_pct,
       ROUND(100.0 * SUM(COALESCE(ordered_w8, 0)) / COUNT(*), 1) AS week8_pct
FROM flags
GROUP BY signup_channel
ORDER BY week8_pct DESC;
