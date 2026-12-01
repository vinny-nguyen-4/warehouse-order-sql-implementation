# ENH-01: Ship-Complete for Wholesale Orders

## Request
Peachtree's retail customers charge back for partial shipments. Wholesale orders must ship complete, while DTC orders keep shipping whatever is available.

## Requirements
1. A wholesale order is **released** only if every line can be filled in full from sellable stock.
2. Otherwise it is **held** with the status `HOLD - ship complete`.
3. DTC orders are always released (partial shipments allowed).
4. Expired lots are not sellable stock.
5. When orders compete for the same SKU, the earlier order gets the stock first.

## Design
`sql/reports/20_ship_complete_release.sql` computes running demand per SKU in order-time sequence (`SUM() OVER (PARTITION BY sku ORDER BY order_ts)`) and compares it to sellable stock. A line is short when running demand exceeds stock. A wholesale order with any short line is held.

## Result on the client data
Of 121 open orders, all 103 DTC orders are released. 7 of 18 wholesale orders are held because at least one SKU is out of stock in reserve.

## Test cases
See `test_cases.md` (TC-06 to TC-09). They run on a small hand-built dataset where the right answer is known in advance.
