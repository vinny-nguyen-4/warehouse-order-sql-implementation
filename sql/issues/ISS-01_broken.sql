-- ISS-01 (broken): unit fill rate joined shipment lines on order_id only.
-- Orders split across shipments or with several lines multiply rows, so units shipped are over-counted.
SELECT ROUND(SUM(sl.qty_shipped) / SUM(ol.qty_ordered), 4) AS unit_fill_rate
FROM order_lines ol
JOIN shipment_lines sl ON sl.order_id = ol.order_id;
