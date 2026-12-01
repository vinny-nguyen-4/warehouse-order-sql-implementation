-- ENH-01: ship-complete for wholesale orders.
-- A wholesale order may be released to the floor only when every line can be filled in full
-- from sellable stock; otherwise it is held. Demand is served in order-time sequence per SKU.
WITH open_lines AS (
    SELECT ol.*, os.order_ts, os.customer_type
    FROM order_lines ol JOIN order_status os USING (order_id)
    WHERE os.first_ship_date IS NULL
),
stock AS (
    SELECT sku, SUM(qty_each) AS sellable_qty
    FROM inventory_each
    WHERE expiration_date IS NULL OR expiration_date > DATE '2026-09-01'
    GROUP BY sku
),
queued AS (
    SELECT ol.*, COALESCE(s.sellable_qty, 0) AS sellable_qty,
           SUM(ol.qty_ordered) OVER (PARTITION BY ol.sku ORDER BY ol.order_ts, ol.order_id, ol.line_no) AS cum_demand
    FROM open_lines ol LEFT JOIN stock s USING (sku)
)
SELECT order_id, customer_type, MIN(order_ts) AS order_ts, COUNT(*) AS lines,
       SUM(CASE WHEN cum_demand > sellable_qty THEN 1 ELSE 0 END) AS short_lines,
       CASE WHEN customer_type = 'Wholesale' AND SUM(CASE WHEN cum_demand > sellable_qty THEN 1 ELSE 0 END) > 0
            THEN 'HOLD - ship complete' ELSE 'RELEASE' END AS release_decision
FROM queued
GROUP BY order_id, customer_type
ORDER BY order_ts;
