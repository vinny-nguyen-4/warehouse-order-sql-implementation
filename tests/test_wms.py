"""Tests for the business rules, report logic, issue fixes and the ENH-01 enhancement.

Test case IDs match docs/test_cases.md.
"""
from datetime import date, datetime

import duckdb
import pandas as pd
import pytest

from wms import SQL, connect, run_issue, run_report


@pytest.fixture(scope="module")
def con():
    return connect()


# ---------- RULE-01: order cutoff ----------
@pytest.mark.parametrize("ts, expected", [
    (datetime(2026, 8, 3, 13, 59), date(2026, 8, 3)),   # TC-01 Monday before cutoff -> same day
    (datetime(2026, 8, 3, 14, 0), date(2026, 8, 4)),    # TC-02 Monday at cutoff -> Tuesday
    (datetime(2026, 8, 7, 15, 30), date(2026, 8, 10)),  # TC-03 Friday after cutoff -> Monday
    (datetime(2026, 8, 8, 9, 0), date(2026, 8, 10)),    # TC-04 Saturday -> Monday
    (datetime(2026, 8, 9, 9, 0), date(2026, 8, 10)),    # TC-05 Sunday -> Monday
])
def test_cutoff_rule(con, ts, expected):
    assert con.execute("SELECT promised_ship_date(?::TIMESTAMP)", [ts]).fetchone()[0] == expected


# ---------- data integrity ----------
def test_every_line_belongs_to_an_order(con):
    assert con.execute("SELECT COUNT(*) FROM order_lines LEFT JOIN orders USING (order_id) "
                       "WHERE orders.order_id IS NULL").fetchone()[0] == 0


def test_never_ship_more_than_ordered(con):
    over = con.execute("""
        SELECT COUNT(*) FROM (SELECT order_id, line_no, SUM(qty_shipped) q FROM shipment_lines GROUP BY ALL) s
        JOIN order_lines USING (order_id, line_no) WHERE s.q > qty_ordered""").fetchone()[0]
    assert over == 0


# ---------- issue fixes ----------
def test_iss01_fill_rate_no_longer_overstated(con):
    broken, fixed = run_issue(con, "ISS-01", "broken"), run_issue(con, "ISS-01", "fixed")
    assert broken > fixed and 0 < fixed <= 1


def test_iss02_unshipped_orders_count_as_late(con):
    assert run_issue(con, "ISS-02", "fixed") < run_issue(con, "ISS-02", "broken")


def test_iss03_case_rows_converted_to_eaches(con):
    gap = run_issue(con, "ISS-03", "fixed") - run_issue(con, "ISS-03", "broken")
    expected = con.execute("SELECT SUM(qty * (each_per_case - 1)) FROM inventory JOIN items USING (sku) "
                           "WHERE uom = 'CS'").fetchone()[0]
    assert gap == expected > 0


def test_iss04_expired_lots_never_allocated(con):
    assert run_issue(con, "ISS-04", "broken") > 0
    assert run_issue(con, "ISS-04", "fixed") == 0


def test_iss05_cutoff_rule_fixes_false_lates(con):
    assert run_issue(con, "ISS-05", "fixed") > run_issue(con, "ISS-05", "broken")


# ---------- allocation ----------
def test_allocation_never_exceeds_demand_or_lot(con):
    a = run_report(con, "14_allocation")
    demand = con.execute("""SELECT sku, SUM(qty_ordered) d FROM order_lines JOIN order_status USING (order_id)
                            WHERE first_ship_date IS NULL GROUP BY sku""").df().set_index("sku").d
    per_sku = a.groupby("sku").allocated_qty.sum()
    assert (per_sku <= demand.reindex(per_sku.index)).all()
    assert (a.allocated_qty <= a.qty_each).all()


def test_fefo_allocates_earliest_expiry_first(con):
    a = run_report(con, "14_allocation")
    food = a[a.allocation_rule == "FEFO"].sort_values(["sku", "pick_seq"])
    for _, g in food.groupby("sku"):
        exp = pd.to_datetime(g.expiration_date)
        assert exp.is_monotonic_increasing


# ---------- ENH-01 ship-complete (hand-built fixture) ----------
def fixture_con() -> duckdb.DuckDBPyConnection:
    """Tiny warehouse: SKU X has 10 sellable + 50 expired; SKU Y has 100."""
    c = duckdb.connect()
    c.execute("CREATE TABLE items AS SELECT * FROM (VALUES ('X','Food',12,true),('Y','Gear',6,false)) "
              "t(sku,item_class,each_per_case,lot_controlled)")
    c.execute("CREATE TABLE locations AS SELECT * FROM (VALUES ('R-1','R','RESERVE',0,999),('R-2','R','RESERVE',0,999),"
              "('R-3','R','RESERVE',0,999)) t(location_id,zone,location_type,min_qty,max_qty)")
    c.execute("CREATE TABLE inventory AS SELECT * FROM (VALUES "
              "('R-1','X','X1',DATE '2026-06-01',DATE '2026-12-01',10,'EA'),"
              "('R-2','X','X0',DATE '2026-05-01',DATE '2026-08-01',50,'EA'),"
              "('R-3','Y','Y1',DATE '2026-06-01',NULL,100,'EA')) "
              "t(location_id,sku,lot,received_date,expiration_date,qty,uom)")
    c.execute("CREATE TABLE pick_rules AS SELECT * FROM (VALUES ('Food','FEFO'),('Gear','FIFO')) t(item_class,allocation_rule)")
    c.execute("CREATE TABLE orders AS SELECT * FROM (VALUES "
              "('W1','Wholesale',TIMESTAMP '2026-08-31 09:00'),"   # needs 12 X -> short -> HOLD
              "('W2','Wholesale',TIMESTAMP '2026-08-31 10:00'),"   # needs 20 Y -> RELEASE
              "('D1','DTC',TIMESTAMP '2026-08-31 11:00')) "        # needs 5 X -> short but DTC -> RELEASE
              "t(order_id,customer_type,order_ts)")
    c.execute("CREATE TABLE order_lines AS SELECT * FROM (VALUES ('W1',1,'X',12),('W1',2,'Y',5),('W2',1,'Y',20),"
              "('D1',1,'X',5)) t(order_id,line_no,sku,qty_ordered)")
    c.execute("CREATE TABLE shipments (shipment_id VARCHAR, order_id VARCHAR, ship_ts TIMESTAMP, carrier VARCHAR)")
    c.execute("CREATE TABLE shipment_lines (shipment_id VARCHAR, order_id VARCHAR, line_no INT, qty_shipped INT)")
    c.execute((SQL / "00_setup.sql").read_text())
    return c


def release_decisions() -> dict[str, str]:
    c = fixture_con()
    df = c.execute((SQL / "reports" / "20_ship_complete_release.sql").read_text()).df()
    return dict(zip(df.order_id, df.release_decision))


def test_enh01_tc06_wholesale_with_short_line_is_held():
    assert release_decisions()["W1"] == "HOLD - ship complete"


def test_enh01_tc07_wholesale_fully_covered_is_released():
    assert release_decisions()["W2"] == "RELEASE"


def test_enh01_tc08_dtc_orders_are_never_held():
    assert release_decisions()["D1"] == "RELEASE"


def test_enh01_tc09_expired_stock_does_not_count_as_sellable():
    # 60 units of X exist, but only 10 are sellable, so W1's 12 units cannot be filled
    c = fixture_con()
    sellable = c.execute("SELECT SUM(qty_each) FROM inventory_each WHERE sku = 'X' AND "
                         "(expiration_date IS NULL OR expiration_date > DATE '2026-09-01')").fetchone()[0]
    assert sellable == 10 and release_decisions()["W1"].startswith("HOLD")


# ---------- README numbers must match a fresh run ----------
def test_readme_numbers_match_output():
    import json
    from wms import OUT, ROOT
    m = json.loads((OUT / "metrics.json").read_text())
    readme = (ROOT / "README.md").read_text()
    assert f"{m['unit_fill_rate'] * 100:.1f}%" in readme
    assert f"{m['on_time_rate'] * 100:.1f}%" in readme
    assert f"{m['overall_exact_count_rate'] * 100:.1f}%" in readme
    assert f"| {m['pick_faces_needing_replenishment']} " in readme
    assert f"{m['wholesale_orders_held']} of 18" in readme
    issues = pd.read_csv(OUT / "issue_comparison.csv").set_index("issue")
    assert f"{issues.loc['ISS-03', 'broken']:,.0f} → {issues.loc['ISS-03', 'fixed']:,.0f}" in readme
