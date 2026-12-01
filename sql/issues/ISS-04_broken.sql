-- ISS-04 (broken): FEFO allocation had no expiration filter, so the "first expiring" lot picked
-- for Food was often already expired. Counts units allocated from expired lots.
WITH demand AS (
    SELECT ol.sku, SUM(ol.qty_ordered) AS demand_qty
    FROM order_lines ol JOIN order_status os USING (order_id)
    WHERE os.first_ship_date IS NULL GROUP BY ol.sku
),
lots AS (
    SELECT i.*, ROW_NUMBER() OVER (PARTITION BY i.sku
           ORDER BY CASE WHEN pr.allocation_rule = 'FEFO' THEN i.expiration_date END NULLS LAST,
                    i.received_date, i.lot) AS pick_seq
    FROM inventory_each i JOIN items it USING (sku) JOIN pick_rules pr USING (item_class)
),
running AS (
    SELECT l.*, d.demand_qty,
           COALESCE(SUM(l.qty_each) OVER (PARTITION BY l.sku ORDER BY l.pick_seq
                    ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS qty_before
    FROM lots l JOIN demand d USING (sku)
)
SELECT COALESCE(SUM(greatest(0, least(qty_each, demand_qty - qty_before))), 0) AS expired_units_allocated
FROM running
WHERE demand_qty > qty_before AND expiration_date <= DATE '2026-09-01';
