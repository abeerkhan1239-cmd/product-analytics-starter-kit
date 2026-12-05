-- 03 Funnel: of all sessions, how many reach each step, and where do most people drop?
-- Counted per session (one person can have many sessions).

-- name: funnel
WITH steps(step_no, event_name) AS (
  VALUES (1, 'app_opened'), (2, 'product_viewed'), (3, 'added_to_cart'),
         (4, 'checkout_started'), (5, 'payment_submitted'), (6, 'order_completed')
),
reached AS (
  SELECT s.step_no, s.event_name, COUNT(DISTINCT e.session_id) AS sessions
  FROM steps s
  LEFT JOIN events e ON e.event_name = s.event_name
  GROUP BY s.step_no, s.event_name
)
SELECT step_no,
       event_name AS step,
       sessions,
       ROUND(100.0 * sessions / FIRST_VALUE(sessions) OVER (ORDER BY step_no), 1) AS pct_of_sessions,
       ROUND(100.0 * sessions / LAG(sessions) OVER (ORDER BY step_no), 1) AS pct_of_previous_step
FROM reached
ORDER BY step_no;

-- name: funnel_by_platform
-- Same funnel split by platform, as step conversion rates.
WITH s AS (
  SELECT platform, session_id,
         MAX(event_name = 'app_opened') AS opened,
         MAX(event_name = 'product_viewed') AS viewed,
         MAX(event_name = 'added_to_cart') AS carted,
         MAX(event_name = 'checkout_started') AS checkout,
         MAX(event_name = 'payment_submitted') AS paid,
         MAX(event_name = 'order_completed') AS ordered
  FROM events
  WHERE session_id IS NOT NULL
  GROUP BY platform, session_id
)
SELECT platform,
       SUM(opened) AS sessions,
       ROUND(100.0 * SUM(viewed) / SUM(opened), 1) AS open_to_view,
       ROUND(100.0 * SUM(carted) / SUM(viewed), 1) AS view_to_cart,
       ROUND(100.0 * SUM(checkout) / SUM(carted), 1) AS cart_to_checkout,
       ROUND(100.0 * SUM(paid) / SUM(checkout), 1) AS checkout_to_pay,
       ROUND(100.0 * SUM(ordered) / SUM(paid), 1) AS payment_success,
       ROUND(100.0 * SUM(ordered) / SUM(opened), 1) AS session_conversion
FROM s
GROUP BY platform
ORDER BY sessions DESC;
