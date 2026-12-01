-- Cycle count accuracy by zone: exact-match rate and within-2% rate.
SELECT l.zone,
       COUNT(*)                                                                    AS counts,
       ROUND(AVG(CASE WHEN c.counted_qty = c.system_qty THEN 1 ELSE 0 END), 4)      AS exact_match_rate,
       ROUND(AVG(CASE WHEN abs(c.counted_qty - c.system_qty) <= 0.02 * greatest(c.system_qty, 1)
                      THEN 1 ELSE 0 END), 4)                                        AS within_2pct_rate,
       SUM(c.counted_qty - c.system_qty)                                            AS net_variance_units
FROM cycle_counts c
JOIN locations l USING (location_id)
GROUP BY l.zone
ORDER BY l.zone;
