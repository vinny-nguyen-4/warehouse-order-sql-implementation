-- ISS-03 (broken): on-hand total summed the qty column, mixing cases (CS) and eaches (EA).
SELECT SUM(qty) AS units_on_hand FROM inventory;
