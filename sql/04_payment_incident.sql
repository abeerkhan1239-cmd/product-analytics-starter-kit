-- 04 Payment incident: the platform funnel shows Android losing people after "Pay".
-- These queries find when it started, which release and payment method, and what it cost.

-- name: payment_success_weekly
SELECT DATE(timestamp, '-' || ((CAST(STRFTIME('%w', timestamp) AS INT) + 6) % 7) || ' days') AS week,
       platform,
       SUM(event_name = 'payment_submitted') AS payments,
       SUM(event_name = 'order_completed') AS orders,
       ROUND(100.0 * SUM(event_name = 'order_completed') / SUM(event_name = 'payment_submitted'), 1) AS success_pct
FROM events
WHERE event_name IN ('payment_submitted', 'order_completed')
GROUP BY week, platform
HAVING payments >= 30
ORDER BY week, platform;

-- name: payment_success_by_version_method
SELECT p.platform, p.app_version, p.payment_method,
       COUNT(*) AS payments,
       SUM(o.session_id IS NOT NULL) AS orders,
       ROUND(100.0 * SUM(o.session_id IS NOT NULL) / COUNT(*), 1) AS success_pct,
       (SELECT error_code FROM events f
         WHERE f.event_name = 'payment_failed' AND f.platform = p.platform
           AND f.app_version = p.app_version AND f.payment_method = p.payment_method
         GROUP BY error_code ORDER BY COUNT(*) DESC LIMIT 1) AS top_error
FROM events p
LEFT JOIN events o ON o.session_id = p.session_id AND o.event_name = 'order_completed'
WHERE p.event_name = 'payment_submitted'
GROUP BY p.platform, p.app_version, p.payment_method
HAVING payments >= 50
ORDER BY success_pct;

-- name: incident_cost
-- Lost orders = payments on the broken combination x (normal success rate - actual success rate).
-- "Normal" = Android PayPal on every other app version.
WITH pay AS (
  SELECT p.app_version,
         o.session_id IS NOT NULL AS ok
  FROM (SELECT DISTINCT session_id, app_version
        FROM events WHERE event_name = 'payment_submitted'
          AND platform = 'android' AND payment_method = 'paypal') p
  LEFT JOIN events o ON o.session_id = p.session_id AND o.event_name = 'order_completed'
),
rates AS (
  SELECT AVG(CASE WHEN app_version <> '4.2.0' THEN ok END) AS normal_rate,
         AVG(CASE WHEN app_version = '4.2.0' THEN ok END) AS broken_rate,
         SUM(app_version = '4.2.0') AS broken_payments
  FROM pay
),
aov AS (SELECT AVG(order_value) AS avg_order_value FROM orders WHERE platform = 'android')
SELECT broken_payments,
       ROUND(100 * normal_rate, 1) AS normal_success_pct,
       ROUND(100 * broken_rate, 1) AS broken_success_pct,
       ROUND(broken_payments * (normal_rate - broken_rate)) AS lost_orders,
       ROUND(avg_order_value, 2) AS avg_order_value,
       ROUND(broken_payments * (normal_rate - broken_rate) * avg_order_value) AS lost_revenue_eur
FROM rates, aov;
