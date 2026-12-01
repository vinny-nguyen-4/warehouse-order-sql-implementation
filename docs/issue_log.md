# Issue Log

Issues found while validating reports during the (simulated) implementation. Each has the broken query, the fixed query, and an automated test. Numbers are from `output/issue_comparison.csv`.

| ID | Symptom reported | Root cause | Fix | Before → after | Test |
|---|---|---|---|---|---|
| ISS-01 | Unit fill rate looked too good | Shipment lines were joined on `order_id` only. Orders with several lines or split shipments multiplied rows | Aggregate shipments per line, then join on `order_id` **and** `line_no`; LEFT JOIN so unshipped lines count | 96.2% → **94.4%** | `test_iss01_*` |
| ISS-02 | On-time rate higher than the floor's own count | INNER JOIN to shipments silently dropped orders that never shipped | LEFT JOIN; an order past its promise with no shipment is late | 90.7% → **88.5%** | `test_iss02_*` |
| ISS-03 | On-hand units didn't match the cycle-count team's numbers | 32 reserve rows are stored in cases (CS) and were summed as eaches | Convert with the item's case pack (RULE-02) in the `inventory_each` view | 126,108 → **131,469** units | `test_iss03_*` |
| ISS-04 | Pickers sent to expired food lots | FEFO sorted by expiration but never excluded lots already expired | Filter out lots expiring on or before the as-of date | 52 → **0** expired units allocated | `test_iss04_*` |
| ISS-05 | Most orders flagged late | Promise date used the order date, ignoring the 2pm cutoff and weekends | Promise date from the cutoff rule (RULE-01) | 29.9% → **88.5%** on time | `test_iss05_*` |

## How each was worked
1. **Reproduce:** run the report and compare to an independent count (floor counts, a single order traced by hand).
2. **Isolate:** trace one affected order or SKU through each join and check row counts after every step.
3. **Fix and prove:** write the corrected query, keep the broken one in `sql/issues/` for reference, and add a test that fails on the broken logic.
