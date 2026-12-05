-- 01 Data quality: check the raw events against the tracking plan before any analysis.
-- One row per check. rows_affected = 0 means the check passed.

-- name: data_quality
WITH plan AS (SELECT event_name FROM tracking_plan)
SELECT 'Events not in the tracking plan' AS check_name,
       COUNT(*) AS rows_affected,
       GROUP_CONCAT(DISTINCT event_name) AS detail
FROM raw_events
WHERE event_name NOT IN (SELECT event_name FROM plan)

UNION ALL
SELECT 'Duplicate event_id (retries)',
       SUM(n - 1),
       COUNT(*) || ' event_ids sent more than once'
FROM (SELECT event_id, COUNT(*) AS n FROM raw_events GROUP BY event_id HAVING n > 1)

UNION ALL
SELECT 'Missing user_id',
       COUNT(*),
       GROUP_CONCAT(DISTINCT event_name)
FROM raw_events
WHERE user_id IS NULL OR user_id = ''

UNION ALL
SELECT 'order_completed without order_value',
       COUNT(*),
       GROUP_CONCAT(DISTINCT platform)
FROM raw_events
WHERE LOWER(REPLACE(event_name, ' ', '_')) = 'order_completed'
  AND (order_value IS NULL OR order_value = '')

UNION ALL
SELECT 'payment_submitted without payment_method',
       COUNT(*),
       NULL
FROM raw_events
WHERE event_name = 'payment_submitted' AND (payment_method IS NULL OR payment_method = '')

UNION ALL
SELECT 'Sessions without app_opened',
       COUNT(*),
       NULL
FROM (SELECT session_id FROM raw_events WHERE session_id <> ''
      GROUP BY session_id
      HAVING SUM(event_name = 'app_opened') = 0);

-- name: bad_event_names_by_version
-- Where does the non-plan event name come from? (Answers "which release do we need to fix?")
SELECT event_name, platform, app_version, COUNT(*) AS events,
       MIN(DATE(timestamp)) AS first_seen, MAX(DATE(timestamp)) AS last_seen
FROM raw_events
WHERE event_name NOT IN (SELECT event_name FROM tracking_plan)
GROUP BY event_name, platform, app_version
ORDER BY events DESC;

-- name: ios_orders_if_not_cleaned
-- What a dashboard reading the raw "order_completed" name would have shown for iOS:
-- orders seem to collapse after 4.2.0 shipped, but they were only renamed.
SELECT DATE(timestamp, '-' || ((CAST(STRFTIME('%w', timestamp) AS INT) + 6) % 7) || ' days') AS week,
       SUM(event_name = 'order_completed') AS orders_raw_name_only,
       SUM(event_name IN ('order_completed', 'Order Completed')) AS orders_all_names
FROM raw_events
WHERE platform = 'ios' AND timestamp >= '2026-08-31' AND timestamp < '2026-11-30'
GROUP BY week
ORDER BY week;
