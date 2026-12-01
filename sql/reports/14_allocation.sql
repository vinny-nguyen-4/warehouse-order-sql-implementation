-- Allocate open (unshipped) order demand to inventory lots using the client's pick rules:
-- FEFO (first expired, first out) for Food, FIFO (first received) for everything else.
-- Expired lots are never allocated (ISS-04).
WITH demand AS (
    SELECT ol.sku, SUM(ol.qty_ordered) AS demand_qty
    FROM order_lines ol
    JOIN order_status os USING (order_id)
    WHERE os.first_ship_date IS NULL
    GROUP BY ol.sku
),
lots AS (
    SELECT i.*, pr.allocation_rule,
           ROW_NUMBER() OVER (
               PARTITION BY i.sku
               ORDER BY CASE WHEN pr.allocation_rule = 'FEFO' THEN i.expiration_date END NULLS LAST,
                        i.received_date, i.lot) AS pick_seq
    FROM inventory_each i
    JOIN items it USING (sku)
    JOIN pick_rules pr USING (item_class)
    WHERE i.expiration_date IS NULL OR i.expiration_date > DATE '2026-09-01'
),
running AS (
    SELECT l.*, d.demand_qty,
           COALESCE(SUM(l.qty_each) OVER (PARTITION BY l.sku ORDER BY l.pick_seq
                    ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS qty_before
    FROM lots l JOIN demand d USING (sku)
)
SELECT sku, allocation_rule, pick_seq, location_id, lot, expiration_date, qty_each,
       greatest(0, least(qty_each, demand_qty - qty_before)) AS allocated_qty
FROM running
WHERE demand_qty > qty_before
ORDER BY sku, pick_seq;
