"""Generate a synthetic warehouse + order dataset for a fictional 3PL client.

Client: Peachtree Outdoor Co. (fictional) -- food, apparel and gear sold direct-to-consumer
and wholesale, fulfilled from one warehouse. 90 days of orders (Jun-Aug 2026).

The data deliberately contains the conditions behind the issues in docs/issue_log.md
(split shipments, case-unit inventory rows, expired lots, after-cutoff orders, unshipped
past-due orders) so the broken and fixed queries can be compared on real rows.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2026
DATA = Path(__file__).resolve().parents[1] / "data"
START, END = date(2026, 6, 1), date(2026, 8, 30)
AS_OF = date(2026, 9, 1)
CUTOFF = time(14, 0)  # orders placed before 2pm ship same business day


def next_business_day(d: date) -> date:
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def promised_ship_date(ts: datetime) -> date:
    """Cutoff rule (RULE-01): before 2pm on a business day -> same day, else next business day."""
    d = ts.date()
    if d.weekday() < 5 and ts.time() < CUTOFF:
        return d
    return next_business_day(d)


def generate(seed: int = SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)

    # ---- items ----
    n_items = 300
    cls = rng.choice(["Food", "Apparel", "Gear"], n_items, p=[0.3, 0.4, 0.3])
    items = pd.DataFrame({
        "sku": [f"PO-{i:04d}" for i in range(1, n_items + 1)],
        "item_class": cls,
        "each_per_case": rng.choice([6, 12, 24], n_items),
        "lot_controlled": cls == "Food",
    })

    # ---- locations: one pick face per SKU + reserve rack ----
    pick = pd.DataFrame({
        "location_id": [f"{'A' if i % 2 else 'B'}-{i // 40 + 1:02d}-{i % 40 + 1:02d}" for i in range(n_items)],
        "zone": ["A" if i % 2 else "B" for i in range(n_items)],
        "location_type": "PICK",
        "min_qty": rng.integers(10, 30, n_items),
        "max_qty": rng.integers(60, 120, n_items),
    })
    reserve = pd.DataFrame({
        "location_id": [f"R-{i // 50 + 1:02d}-{i % 50 + 1:02d}" for i in range(900)],
        "zone": "R", "location_type": "RESERVE", "min_qty": 0, "max_qty": 2000,
    })
    locations = pd.concat([pick, reserve], ignore_index=True)

    # ---- inventory: pick face (eaches) + 1-3 reserve lots per SKU ----
    inv_rows = []
    res_ids = list(reserve.location_id)
    rng.shuffle(res_ids)
    case_skus = set(rng.choice(items.sku, 15, replace=False))  # reserve recorded in cases (ISS-03)
    short_skus = set(rng.choice(items.sku, 25, replace=False))  # stocked out in reserve (drives ENH-01 holds)
    r = 0
    for i, it in items.iterrows():
        pick_qty = int(rng.integers(0, 6)) if it.sku in short_skus else int(rng.integers(0, 90))
        pick_exp = AS_OF + timedelta(days=int(rng.integers(10, 120))) if it.lot_controlled else None
        inv_rows.append((pick.location_id[i], it.sku, f"L{i:04d}-P", AS_OF - timedelta(days=int(rng.integers(10, 60))),
                         pick_exp, pick_qty, "EA"))
        for k in range(0 if it.sku in short_skus else int(rng.integers(1, 4))):
            received = AS_OF - timedelta(days=int(rng.integers(5, 200)))
            exp = None
            if it.lot_controlled:
                # ~12% of food lots are already expired (ISS-04)
                exp = AS_OF - timedelta(days=int(rng.integers(1, 30))) if rng.random() < 0.12 else \
                    AS_OF + timedelta(days=int(rng.integers(20, 300)))
            if it.sku in case_skus:
                qty, uom = int(rng.integers(5, 30)), "CS"
            else:
                qty, uom = int(rng.integers(50, 400)), "EA"
            inv_rows.append((res_ids[r], it.sku, f"L{i:04d}-{k}", received, exp, qty, uom))
            r += 1
    inventory = pd.DataFrame(inv_rows, columns=["location_id", "sku", "lot", "received_date",
                                                "expiration_date", "qty", "uom"])

    # ---- orders and lines ----
    n_orders = 5000
    days = (END - START).days + 1
    order_dates = [START + timedelta(days=int(d)) for d in rng.integers(0, days, n_orders)]
    order_ts = [datetime.combine(d, time(int(h), int(m))) for d, h, m in
                zip(order_dates, rng.integers(6, 23, n_orders), rng.integers(0, 60, n_orders))]
    orders = pd.DataFrame({
        "order_id": [f"SO-{i:05d}" for i in range(1, n_orders + 1)],
        "customer_type": rng.choice(["DTC", "Wholesale"], n_orders, p=[0.8, 0.2]),
        "order_ts": order_ts,
    }).sort_values("order_ts").reset_index(drop=True)
    orders["order_id"] = [f"SO-{i:05d}" for i in range(1, n_orders + 1)]

    lines = []
    for oid, ctype in zip(orders.order_id, orders.customer_type):
        n_lines = int(rng.integers(3, 9)) if ctype == "Wholesale" else int(rng.integers(1, 4))
        for ln, sku in enumerate(rng.choice(items.sku, n_lines, replace=False), start=1):
            qty = int(rng.integers(6, 48)) if ctype == "Wholesale" else int(rng.integers(1, 4))
            lines.append((oid, ln, sku, qty))
    order_lines = pd.DataFrame(lines, columns=["order_id", "line_no", "sku", "qty_ordered"])

    # ---- shipments ----
    ships, ship_lines = [], []
    sid = 0
    carriers = ["UPS", "FedEx", "USPS", "LTL"]
    for o in orders.itertuples():
        promise = promised_ship_date(o.order_ts)
        u = rng.random()
        if u < 0.025 or promise >= AS_OF:            # never shipped (ISS-02)
            continue
        delay = 0 if u < 0.90 else int(rng.integers(1, 4))
        ship_day = promise + timedelta(days=delay)
        if ship_day >= AS_OF:
            continue
        ol = order_lines[order_lines.order_id == o.order_id]
        split = rng.random() < 0.07 and len(ol) > 1    # two shipments (ISS-01)
        groups = [ol.iloc[: len(ol) // 2], ol.iloc[len(ol) // 2:]] if split else [ol]
        for g_i, g in enumerate(groups):
            sid += 1
            s_id = f"SH-{sid:05d}"
            ts = datetime.combine(ship_day + timedelta(days=g_i), time(int(rng.integers(15, 20)), 0))
            carrier = "LTL" if o.customer_type == "Wholesale" else carriers[int(rng.integers(0, 3))]
            ships.append((s_id, o.order_id, ts, carrier))
            for line in g.itertuples():
                v = rng.random()
                shipped = 0 if v < 0.02 else (int(line.qty_ordered * rng.uniform(0.3, 0.9)) if v < 0.06
                                              else line.qty_ordered)
                ship_lines.append((s_id, o.order_id, line.line_no, shipped))
    shipments = pd.DataFrame(ships, columns=["shipment_id", "order_id", "ship_ts", "carrier"])
    shipment_lines = pd.DataFrame(ship_lines, columns=["shipment_id", "order_id", "line_no", "qty_shipped"])

    # ---- cycle counts ----
    n_counts = 1500
    loc_sample = inventory.sample(n_counts, replace=True, random_state=seed).reset_index(drop=True)
    diff = np.where(rng.random(n_counts) < 0.88, 0, rng.integers(-8, 6, n_counts))
    cycle_counts = pd.DataFrame({
        "count_id": [f"CC-{i:05d}" for i in range(1, n_counts + 1)],
        "location_id": loc_sample.location_id, "sku": loc_sample.sku,
        "count_date": [START + timedelta(days=int(d)) for d in rng.integers(0, days, n_counts)],
        "system_qty": loc_sample.qty,
        "counted_qty": np.maximum(loc_sample.qty + diff, 0),
    })

    pick_rules = pd.DataFrame({"item_class": ["Food", "Apparel", "Gear"],
                               "allocation_rule": ["FEFO", "FIFO", "FIFO"]})
    return {"items": items, "locations": locations, "inventory": inventory, "orders": orders,
            "order_lines": order_lines, "shipments": shipments, "shipment_lines": shipment_lines,
            "cycle_counts": cycle_counts, "pick_rules": pick_rules}


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    for name, df in generate().items():
        df.to_csv(DATA / f"{name}.csv", index=False)
        print(f"{name:15s} {len(df):>6,} rows")
