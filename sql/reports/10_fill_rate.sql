-- Fill rate by week for orders due before the as-of date.
-- Line fill = share of order lines shipped in full; unit fill = units shipped / units ordered.
WITH shipped AS (            -- aggregate first so split shipments don't duplicate lines (ISS-01)
    SELECT order_id, line_no, SUM(qty_shipped) AS qty_shipped
    FROM shipment_lines
    GROUP BY order_id, line_no
)
SELECT date_trunc('week', os.promised_date)                         AS week,
       COUNT(*)                                                      AS lines,
       ROUND(AVG(CASE WHEN COALESCE(s.qty_shipped, 0) >= ol.qty_ordered THEN 1 ELSE 0 END), 4) AS line_fill_rate,
       ROUND(SUM(COALESCE(s.qty_shipped, 0)) / SUM(ol.qty_ordered), 4) AS unit_fill_rate
FROM order_lines ol
JOIN order_status os USING (order_id)
LEFT JOIN shipped s USING (order_id, line_no)
WHERE os.promised_date < DATE '2026-09-01'
GROUP BY week
ORDER BY week;
