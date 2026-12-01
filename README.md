# Warehouse & Order Management: SQL Implementation Project

A simulated software implementation for a fictional 3PL client: a warehouse and order database in DuckDB, client configuration (order cutoff, FEFO/FIFO pick rules), operational SQL reports, five report defects found and fixed with root-cause notes, and a tested client enhancement (ship-complete for wholesale orders).

> The client (Peachtree Outdoor Co.) and all data are fictional. The dataset is synthetic and comes from a seeded script.

## Results

On 5,000 orders and 13,343 order lines over 90 days:

| Metric | Value |
|---|---|
| Unit fill rate | 94.4% |
| Line fill rate (lines shipped in full) | 91.8% |
| On-time ship rate (2pm cutoff rule) | 88.5% |
| Cycle counts matching system exactly | 90.3% |
| Pick faces below minimum | 95 (26 with no reserve stock, so they need a reorder) |
| Open wholesale orders held for ship-complete | 7 of 18 |

### Issues found and fixed

| ID | Problem | Broken → fixed |
|---|---|---|
| ISS-01 | Join fan-out overstated fill rate | 96.2% → 94.4% |
| ISS-02 | INNER JOIN hid orders that never shipped | 90.7% → 88.5% on time |
| ISS-03 | Case and each quantities summed together | 126,108 → 131,469 units on hand |
| ISS-04 | FEFO allocated expired food lots | 52 → 0 expired units |
| ISS-05 | Promise date ignored the 2pm cutoff and weekends | 29.9% → 88.5% on time |

Root causes and the troubleshooting steps are in [docs/issue_log.md](docs/issue_log.md). The tests also caught a defect in my own generated data: food pick-face lots had no expiration date, so FEFO couldn't rank them. I fixed the generator and kept the test.

## What's inside

```
sql/00_setup.sql              business rules: cutoff macro, case-to-each view, order status view
sql/reports/                  fill rate, on-time shipping, inventory accuracy, replenishment,
                              FEFO/FIFO allocation, ship-complete release (ENH-01)
sql/issues/                   broken and fixed version of each defect query
src/generate_data.py          synthetic client data (items, locations, lots, orders, shipments, counts)
src/wms.py                    builds the database, runs every report, compares broken vs fixed
tests/test_wms.py             19 tests: cutoff rule, data integrity, issue regressions, allocation, ENH-01
docs/                         implementation notes, issue log, ENH-01 spec, test cases
output/wms_reports.xlsx       every report plus the issue comparison, one tab each
```

## SQL techniques used
CTEs, LEFT vs INNER joins, multi-key joins, pre-aggregation to prevent fan-out, conditional aggregation, COALESCE and NULL handling, window functions (`ROW_NUMBER`, `RANK`, running `SUM() OVER`), macros for reusable business rules, and views.

## Run it

```bash
pip install -r requirements.txt
python src/generate_data.py
python src/wms.py
pytest
```

## Skills demonstrated
- **Implementation consulting:** client configuration (cutoff, pick rules), an enhancement spec, test cases and release logic
- **SQL troubleshooting:** reproduce, isolate and fix report defects, then guard them with regression tests
- **Supply chain:** fill rate, on-time shipping, cycle count accuracy, replenishment, lot control, FEFO/FIFO allocation, ship-complete orders
- **Testing:** pytest with a hand-built fixture where the right answer is known in advance
