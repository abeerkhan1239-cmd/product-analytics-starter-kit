-- 02 Clean events: fix what 01 found, so every later query reads one trusted table.
--   * keep one row per event_id (drop retries)
--   * map event names to the tracking-plan spelling ("Order Completed" -> "order_completed")
--   * drop events with no user_id (they cannot be joined to a user)
-- Orders without order_value are kept: they still count as orders, only revenue sums skip them.

-- name: build_events
DROP TABLE IF EXISTS events;
CREATE TABLE events AS
SELECT event_id,
       LOWER(REPLACE(event_name, ' ', '_')) AS event_name,
       timestamp,
       user_id,
       NULLIF(session_id, '') AS session_id,
       platform,
       app_version,
       NULLIF(signup_channel, '') AS signup_channel,
       NULLIF(payment_method, '') AS payment_method,
       NULLIF(error_code, '') AS error_code,
       NULLIF(order_id, '') AS order_id,
       CAST(NULLIF(order_value, '') AS REAL) AS order_value
FROM raw_events
WHERE rowid IN (SELECT MIN(rowid) FROM raw_events GROUP BY event_id)
  AND user_id IS NOT NULL AND user_id <> '';

CREATE INDEX ix_events_session ON events (session_id, event_name);
CREATE INDEX ix_events_user ON events (user_id, event_name);

-- name: build_users
DROP TABLE IF EXISTS users;
CREATE TABLE users AS
SELECT user_id,
       MIN(timestamp) AS signup_at,
       -- ISO week, Monday start: shift to the Monday of the signup week
       DATE(MIN(timestamp), '-' || ((CAST(STRFTIME('%w', MIN(timestamp)) AS INT) + 6) % 7) || ' days') AS cohort_week,
       platform,
       signup_channel
FROM events
WHERE event_name = 'user_signed_up'
GROUP BY user_id;

-- name: build_orders
DROP TABLE IF EXISTS orders;
CREATE TABLE orders AS
SELECT e.user_id, e.order_id, e.timestamp, e.order_value, e.platform, e.app_version,
       CAST(JULIANDAY(e.timestamp) - JULIANDAY(u.signup_at) AS INT) AS days_since_signup
FROM events e
JOIN users u USING (user_id)
WHERE e.event_name = 'order_completed';

-- name: row_counts
SELECT 'raw_events' AS table_name, COUNT(*) AS rows FROM raw_events
UNION ALL SELECT 'events (clean)', COUNT(*) FROM events
UNION ALL SELECT 'users', COUNT(*) FROM users
UNION ALL SELECT 'orders', COUNT(*) FROM orders;
