-- ISS-02 (broken): on-time rate used an INNER JOIN to shipments, so orders that never shipped vanished.
SELECT ROUND(AVG(CASE WHEN CAST(s.ship_ts AS DATE) <= promised_ship_date(o.order_ts) THEN 1 ELSE 0 END), 4) AS on_time_rate
FROM orders o
JOIN (SELECT order_id, MIN(ship_ts) AS ship_ts FROM shipments GROUP BY order_id) s USING (order_id)
WHERE promised_ship_date(o.order_ts) < DATE '2026-09-01';
