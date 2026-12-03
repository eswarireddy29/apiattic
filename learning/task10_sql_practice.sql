-- Task 10 SQL practice.
-- A miniature of the real usage table built in Task 11, so the SQL you learn
-- here is the SQL the project uses.

DROP TABLE IF EXISTS practice_usage;

CREATE TABLE practice_usage (
    id          BIGSERIAL PRIMARY KEY,
    client_id   TEXT        NOT NULL,
    route       TEXT        NOT NULL,
    path        TEXT        NOT NULL,
    signal_type TEXT        NOT NULL,
    count       INTEGER     NOT NULL DEFAULT 0,
    last_seen   TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO practice_usage (client_id, route, path, signal_type, count) VALUES
    ('mobile-ios',      '/orders', 'id',                   'request',  120),
    ('mobile-ios',      '/orders', 'total',                'request',  118),
    ('mobile-ios',      '/orders', 'id',                   'response', 120),
    ('partner-acme',    '/orders', 'legacy_discount_code', 'response',  95),
    ('partner-acme',    '/orders', 'customer.fax',         'response',  95),
    ('admin-dashboard', '/orders', 'customer.name',        'response',  40);

SELECT * FROM practice_usage;

SELECT path, count FROM practice_usage WHERE client_id = 'mobile-ios';

SELECT path, count FROM practice_usage ORDER BY count DESC LIMIT 3;

SELECT path, SUM(count) AS total_uses
FROM practice_usage
GROUP BY path
ORDER BY total_uses DESC;

-- The question the whole product exists to answer:
-- which fields are sent but never requested?
SELECT DISTINCT path
FROM practice_usage
WHERE signal_type = 'response'
  AND path NOT IN (
      SELECT path FROM practice_usage WHERE signal_type = 'request'
  );

CREATE INDEX idx_practice_usage_route_path ON practice_usage (route, path);

EXPLAIN SELECT * FROM practice_usage WHERE route = '/orders' AND path = 'id';
