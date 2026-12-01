-- ISS-03 (fixed): convert cases to eaches with the item's case pack (RULE-02).
SELECT SUM(qty_each) AS units_on_hand FROM inventory_each;
