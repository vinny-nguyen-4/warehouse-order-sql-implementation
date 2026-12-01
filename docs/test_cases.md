# Test Cases

All cases are automated in `tests/test_wms.py`.

## RULE-01: order cutoff
| ID | Order placed | Expected promise date |
|---|---|---|
| TC-01 | Monday 1:59 pm | Same Monday |
| TC-02 | Monday 2:00 pm | Tuesday |
| TC-03 | Friday 3:30 pm | Following Monday |
| TC-04 | Saturday 9:00 am | Monday |
| TC-05 | Sunday 9:00 am | Monday |

## ENH-01: ship-complete (fixture: SKU X has 10 sellable + 50 expired units; SKU Y has 100)
| ID | Scenario | Expected |
|---|---|---|
| TC-06 | Wholesale order W1 needs 12 of X | HOLD - ship complete |
| TC-07 | Wholesale order W2 needs 20 of Y | RELEASE |
| TC-08 | DTC order D1 needs 5 of X, which is short after W1 | RELEASE (partial allowed) |
| TC-09 | Expired units of X are on hand | Not counted as sellable; W1 still held |

## Regression tests for fixed issues
| ID | Check |
|---|---|
| ISS-01 | Fixed fill rate is lower than the broken one and between 0 and 100% |
| ISS-02 | Fixed on-time rate is lower because unshipped past-due orders count as late |
| ISS-03 | Difference between fixed and broken on-hand equals units hidden in case rows |
| ISS-04 | Broken allocation sends expired units; fixed allocation sends none |
| ISS-05 | Cutoff-based on-time rate is higher than the order-date version |

## Allocation and data checks
- No SKU is allocated more than its open demand, and no lot more than it holds.
- Food lots are allocated in expiration order (FEFO).
- Every order line belongs to an order; no line ships more than was ordered.
