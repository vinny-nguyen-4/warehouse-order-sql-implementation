-- ISS-01 (fixed): aggregate shipments per line, then join on order_id AND line_no; keep unshipped lines.
WITH shipped AS (
    SELECT order_id, line_no, SUM(qty_shipped) AS qty_shipped FROM shipment_lines GROUP BY ALL
)
SELECT ROUND(SUM(COALESCE(s.qty_shipped, 0)) / SUM(ol.qty_ordered), 4) AS unit_fill_rate
FROM order_lines ol
JOIN order_status os USING (order_id)
LEFT JOIN shipped s USING (order_id, line_no)
WHERE os.promised_date < DATE '2026-09-01';
