-- Pick faces below their minimum, with sellable reserve stock to refill them.
WITH pick AS (
    SELECT i.location_id, i.sku, i.qty_each AS pick_qty, l.min_qty, l.max_qty
    FROM inventory_each i JOIN locations l USING (location_id)
    WHERE i.location_type = 'PICK'
),
reserve AS (
    SELECT sku, SUM(qty_each) AS reserve_qty
    FROM inventory_each
    WHERE location_type = 'RESERVE'
      AND (expiration_date IS NULL OR expiration_date > DATE '2026-09-01')
    GROUP BY sku
)
SELECT p.location_id, p.sku, p.pick_qty, p.min_qty, p.max_qty,
       COALESCE(r.reserve_qty, 0)                                  AS reserve_qty,
       least(p.max_qty - p.pick_qty, COALESCE(r.reserve_qty, 0))   AS suggested_move_qty,
       RANK() OVER (ORDER BY p.pick_qty * 1.0 / p.min_qty)          AS urgency_rank
FROM pick p
LEFT JOIN reserve r USING (sku)
WHERE p.pick_qty < p.min_qty
ORDER BY urgency_rank;
