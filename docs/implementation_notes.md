# Implementation Notes: Peachtree Outdoor Co. (fictional client)

## Client profile
Peachtree Outdoor Co. sells food (trail snacks), apparel and outdoor gear direct-to-consumer (DTC) and wholesale to retailers, fulfilled from one warehouse. All names and data are fictional.

## Data model

| Table | Grain | Notes |
|---|---|---|
| `items` | one row per SKU | `item_class` (Food, Apparel, Gear), `each_per_case`, `lot_controlled` |
| `locations` | one row per bin | Zones A and B are pick faces with min/max; zone R is reserve rack |
| `inventory` | location × SKU × lot | `qty` with `uom` (EA or CS), received and expiration dates |
| `orders` / `order_lines` | order, order line | `customer_type` (DTC or Wholesale), order timestamp |
| `shipments` / `shipment_lines` | shipment, shipped line | An order can ship in more than one shipment |
| `cycle_counts` | one count | System quantity vs counted quantity |
| `pick_rules` | item class | Allocation rule per class (client configuration) |

## Configuration and business rules

| ID | Rule | Where it lives |
|---|---|---|
| RULE-01 | Order cutoff 2:00 pm. Business-day orders before cutoff ship same day; others ship the next business day (weekends roll to Monday) | `promised_ship_date` macro in `sql/00_setup.sql` |
| RULE-02 | Report inventory in eaches; convert case rows with the item's case pack | `inventory_each` view |
| RULE-03 | Allocation: FEFO for Food, FIFO for Apparel and Gear; never allocate expired lots | `pick_rules` table + `sql/reports/14_allocation.sql` |
| ENH-01 | Wholesale orders ship complete: hold any wholesale order that can't be filled in full | `sql/reports/20_ship_complete_release.sql`; spec in `ENH-01_ship_complete.md` |

## Reports delivered

| Report | Question it answers | Key SQL |
|---|---|---|
| `10_fill_rate` | Did we ship what customers ordered, week by week? | CTE pre-aggregation, LEFT JOIN, COALESCE |
| `11_on_time_shipping` | Did orders leave by their promised date? | Cutoff macro, conditional aggregation |
| `12_inventory_accuracy` | How accurate is inventory by zone? | Tolerance logic, GROUP BY |
| `13_replenishment` | Which pick faces need refilling, and from how much reserve? | CTEs, LEAST, RANK window |
| `14_allocation` | Which lots fill open orders under the pick rules? | ROW_NUMBER and running-SUM windows |
| `20_ship_complete_release` | Which open orders can be released to the floor? | Running demand per SKU vs sellable stock |
