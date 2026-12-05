-- 06 Activation: what early behaviour separates users who stay from users who leave?
-- Group users by how many orders they placed in their first 14 days, then compare how many
-- of them still order in weeks 5 to 8. The bucket where retention jumps is the activation line.

-- name: activation_buckets
WITH eligible AS (
  SELECT * FROM users WHERE DATE(signup_at, '+63 days') <= '2026-11-30'
),
per_user AS (
  SELECT e.user_id,
         SUM(o.days_since_signup < 14) AS early_orders,
         MAX(o.days_since_signup BETWEEN 35 AND 62) AS ordered_w5_8
  FROM eligible e LEFT JOIN orders o USING (user_id)
  GROUP BY e.user_id
)
SELECT CASE WHEN COALESCE(early_orders, 0) >= 3 THEN '3+' ELSE CAST(COALESCE(early_orders, 0) AS TEXT) END AS early_orders,
       COUNT(*) AS users,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_users,
       ROUND(100.0 * SUM(COALESCE(ordered_w5_8, 0)) / COUNT(*), 1) AS retained_w5_8_pct
FROM per_user
GROUP BY 1
ORDER BY 1;

-- name: activation_rate_by_cohort
-- Share of each signup cohort that reached the activation line (2+ orders in 14 days).
-- This is the number a product team can move week to week, long before retention shows up.
WITH eligible AS (
  SELECT * FROM users WHERE DATE(signup_at, '+14 days') <= '2026-11-30'
)
SELECT e.cohort_week,
       COUNT(DISTINCT e.user_id) AS users,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN x.early_orders >= 2 THEN e.user_id END)
             / COUNT(DISTINCT e.user_id), 1) AS activation_pct
FROM eligible e
LEFT JOIN (SELECT user_id, COUNT(*) AS early_orders FROM orders
           WHERE days_since_signup < 14 GROUP BY user_id) x USING (user_id)
GROUP BY e.cohort_week
ORDER BY e.cohort_week;

-- name: activation_by_platform_period
-- Did the Android PayPal bug (4.2.0, 15 Sep to early Nov) also cost us new users?
-- Compare activation for people who signed up before and during the broken release (signups end Oct 31).
WITH eligible AS (
  SELECT *,
         CASE WHEN signup_at < '2026-09-15' THEN '1 before (Jun 1 - Sep 14)'
              WHEN signup_at < '2026-11-03' THEN '2 during (Sep 15 - Oct 31)'
              ELSE '3 after (Nov 3 -)' END AS period
  FROM users WHERE DATE(signup_at, '+14 days') <= '2026-11-30'
)
SELECT e.period, e.platform,
       COUNT(*) AS users,
       ROUND(100.0 * SUM(COALESCE(x.early_orders, 0) >= 2) / COUNT(*), 1) AS activation_pct
FROM eligible e
LEFT JOIN (SELECT user_id, COUNT(*) AS early_orders FROM orders
           WHERE days_since_signup < 14 GROUP BY user_id) x USING (user_id)
GROUP BY e.period, e.platform
ORDER BY e.period, e.platform;
