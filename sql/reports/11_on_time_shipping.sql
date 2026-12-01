-- On-time ship rate by customer type and month. An order is on time if its first shipment
-- left on or before the promised date (RULE-01). Unshipped orders past their promise are late (ISS-02).
SELECT customer_type,
       date_trunc('month', promised_date)                                  AS month,
       COUNT(*)                                                             AS orders_due,
       SUM(CASE WHEN first_ship_date IS NULL THEN 1 ELSE 0 END)            AS not_shipped,
       ROUND(AVG(CASE WHEN first_ship_date <= promised_date THEN 1 ELSE 0 END), 4) AS on_time_rate
FROM order_status
WHERE promised_date < DATE '2026-09-01'
GROUP BY ALL
ORDER BY customer_type, month;
