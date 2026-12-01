-- ISS-05 (fixed): use the cutoff rule (RULE-01) for the promise date.
SELECT ROUND(AVG(CASE WHEN first_ship_date <= promised_date THEN 1 ELSE 0 END), 4) AS on_time_rate
FROM order_status
WHERE promised_date < DATE '2026-09-01';
