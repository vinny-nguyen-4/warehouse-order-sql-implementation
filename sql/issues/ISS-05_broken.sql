-- ISS-05 (broken): the promise date was the order date, ignoring the 2pm cutoff and weekends,
-- so orders placed after cutoff or on weekends that shipped next business day were flagged late.
SELECT ROUND(AVG(CASE WHEN first_ship_date <= CAST(order_ts AS DATE) THEN 1 ELSE 0 END), 4) AS on_time_rate
FROM order_status
WHERE promised_date < DATE '2026-09-01';
