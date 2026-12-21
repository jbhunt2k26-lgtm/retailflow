"""
Day 2: split the Olist orders and order items into one file per purchase date.

This simulates a source system that drops a daily extract, like the batch feeds
in the EDW. From Day 3 these files are uploaded to S3 'incoming' one day at a time.

Output (rerun-safe: the output folder is rebuilt each run):
    data/landing/orders/dt=YYYY-MM-DD/orders_YYYYMMDD.csv
    data/landing/order_items/dt=YYYY-MM-DD/order_items_YYYYMMDD.csv
    data/landing/<entity>/dt=YYYY-MM-DD/_SUCCESS     (row count + checksum)

Usage:
    python ingestion/split_orders_daily.py
    python ingestion/split_orders_daily.py --start 2018-01-01 --end 2018-01-31
"""

import argparse
import hashlib
import json
import logging
import shutil
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("split_daily")

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
LANDING = ROOT / "data" / "landing"


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_partition(df: pd.DataFrame, entity: str, day: str) -> int:
    """Write one day's rows plus a _SUCCESS control file.

    The control file is the 'trigger file' pattern: downstream jobs only pick up
    a partition once _SUCCESS exists, and can check the row count and checksum.
    """
    out_dir = LANDING / entity / f"dt={day}"
    out_dir.mkdir(parents=True, exist_ok=True)
    data_file = out_dir / f"{entity}_{day.replace('-', '')}.csv"
    df.to_csv(data_file, index=False)

    control = {"entity": entity, "dt": day, "row_count": len(df),
               "file": data_file.name, "md5": md5(data_file)}
    (out_dir / "_SUCCESS").write_text(json.dumps(control), encoding="utf-8")
    return len(df)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", help="first purchase date to write, YYYY-MM-DD")
    parser.add_argument("--end", help="last purchase date to write, YYYY-MM-DD")
    args = parser.parse_args()

    orders = pd.read_csv(RAW / "olist_orders_dataset.csv",
                         parse_dates=["order_purchase_timestamp"])
    items = pd.read_csv(RAW / "olist_order_items_dataset.csv")
    log.info("Read %d orders, %d order items", len(orders), len(items))

    orders["dt"] = orders["order_purchase_timestamp"].dt.strftime("%Y-%m-%d")
    if args.start:
        orders = orders[orders["dt"] >= args.start]
    if args.end:
        orders = orders[orders["dt"] <= args.end]

    # Order items have no date of their own: they take their order's purchase date
    items = items.merge(orders[["order_id", "dt"]], on="order_id", how="inner")

    # Rebuild the landing folders so a rerun never leaves stale files behind
    for entity in ("orders", "order_items"):
        shutil.rmtree(LANDING / entity, ignore_errors=True)

    total_orders = total_items = 0
    for day, day_orders in orders.groupby("dt"):
        total_orders += write_partition(day_orders.drop(columns="dt"), "orders", day)
    for day, day_items in items.groupby("dt"):
        total_items += write_partition(day_items.drop(columns="dt"), "order_items", day)

    days = orders["dt"].nunique()
    log.info("Wrote %d days: %d orders, %d order items", days, total_orders, total_items)

    # Reconciliation: what went in must come out. Interviewers love this check.
    assert total_orders == len(orders), "order count mismatch after split"
    assert total_items == len(items), "order item count mismatch after split"


if __name__ == "__main__":
    main()