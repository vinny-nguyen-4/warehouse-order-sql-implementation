-- ISS-04 (fixed): the allocation report excludes expired lots; count expired units it allocates.
SELECT COALESCE(SUM(a.allocated_qty), 0) AS expired_units_allocated
FROM allocation a
WHERE a.expiration_date <= DATE '2026-09-01';
