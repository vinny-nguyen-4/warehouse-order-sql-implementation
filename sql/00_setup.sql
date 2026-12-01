-- Shared business rules for the Peachtree Outdoor Co. (fictional) implementation.
-- AS_OF date for all reports: 2026-09-01.

-- RULE-01: order cutoff. Orders placed before 14:00 on a business day ship the same day;
-- otherwise they are promised for the next business day (weekends roll to Monday).
CREATE OR REPLACE MACRO next_business_day(d) AS
    CASE dayofweek(d + 1) WHEN 6 THEN d + 3 WHEN 0 THEN d + 2 ELSE d + 1 END;

CREATE OR REPLACE MACRO promised_ship_date(ts) AS
    CASE WHEN dayofweek(CAST(ts AS DATE)) BETWEEN 1 AND 5 AND hour(ts) < 14
         THEN CAST(ts AS DATE)
         ELSE next_business_day(CAST(ts AS DATE)) END;

-- RULE-02: inventory is reported in eaches. Rows stored in cases (CS) are converted.
CREATE OR REPLACE VIEW inventory_each AS
SELECT i.location_id, i.sku, i.lot, i.received_date, i.expiration_date,
       i.qty * CASE i.uom WHEN 'CS' THEN it.each_per_case ELSE 1 END AS qty_each,
       l.zone, l.location_type
FROM inventory i
JOIN items it USING (sku)
JOIN locations l USING (location_id);

-- One row per order with its promise date and first ship date (NULL if never shipped).
CREATE OR REPLACE VIEW order_status AS
SELECT o.order_id, o.customer_type, o.order_ts,
       promised_ship_date(o.order_ts) AS promised_date,
       MIN(CAST(s.ship_ts AS DATE))    AS first_ship_date
FROM orders o
LEFT JOIN shipments s USING (order_id)
GROUP BY ALL;
