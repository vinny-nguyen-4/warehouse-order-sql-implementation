"""Build the DuckDB warehouse database, run every report and compare broken vs fixed issue queries.

Usage:  python src/wms.py
Writes: output/reports/*.csv, output/wms_reports.xlsx, output/issue_comparison.csv, output/metrics.json
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA, SQL, OUT = ROOT / "data", ROOT / "sql", ROOT / "output"
TABLES = ("items", "locations", "inventory", "orders", "order_lines", "shipments",
          "shipment_lines", "cycle_counts", "pick_rules")


def connect() -> duckdb.DuckDBPyConnection:
    """In-memory database loaded from data/*.csv with shared rules and views applied."""
    con = duckdb.connect()
    for t in TABLES:
        con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv_auto('{DATA / (t + '.csv')}')")
    con.execute((SQL / "00_setup.sql").read_text())
    # the allocation result is reused by ENH-01 checks and the ISS-04 fix
    con.execute(f"CREATE TABLE allocation AS {(SQL / 'reports' / '14_allocation.sql').read_text()}")
    return con


def run_report(con: duckdb.DuckDBPyConnection, name: str) -> pd.DataFrame:
    return con.execute((SQL / "reports" / f"{name}.sql").read_text()).df()


def run_issue(con: duckdb.DuckDBPyConnection, issue: str, version: str) -> float:
    return float(con.execute((SQL / "issues" / f"{issue}_{version}.sql").read_text()).fetchone()[0])


def main() -> dict:
    con = connect()
    reports = {p.stem: run_report(con, p.stem) for p in sorted((SQL / "reports").glob("*.sql"))}
    (OUT / "reports").mkdir(parents=True, exist_ok=True)
    for name, df in reports.items():
        df.to_csv(OUT / "reports" / f"{name}.csv", index=False)

    issues = pd.DataFrame([
        {"issue": i, "metric": con.execute((SQL / "issues" / f"{i}_fixed.sql").read_text()).df().columns[0],
         "broken": run_issue(con, i, "broken"), "fixed": run_issue(con, i, "fixed")}
        for i in ("ISS-01", "ISS-02", "ISS-03", "ISS-04", "ISS-05")
    ])
    issues.to_csv(OUT / "issue_comparison.csv", index=False)

    with pd.ExcelWriter(OUT / "wms_reports.xlsx") as xl:
        issues.to_excel(xl, sheet_name="Issue Fixes", index=False)
        for name, df in reports.items():
            df.to_excel(xl, sheet_name=name[:31], index=False)

    rel = reports["20_ship_complete_release"]
    alloc = reports["14_allocation"]
    acc = reports["12_inventory_accuracy"]
    metrics = {
        "orders": int(con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]),
        "order_lines": int(con.execute("SELECT COUNT(*) FROM order_lines").fetchone()[0]),
        "unit_fill_rate": issues.set_index("issue").loc["ISS-01", "fixed"],
        "on_time_rate": issues.set_index("issue").loc["ISS-02", "fixed"],
        "pick_faces_needing_replenishment": int(len(reports["13_replenishment"])),
        "open_orders": int(len(rel)),
        "wholesale_orders_held": int((rel.release_decision != "RELEASE").sum()),
        "units_allocated": int(alloc.allocated_qty.sum()),
        "overall_exact_count_rate": round(float((acc.exact_match_rate * acc.counts).sum() / acc.counts.sum()), 4),
    }
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(issues.to_string(index=False))
    print(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    main()
