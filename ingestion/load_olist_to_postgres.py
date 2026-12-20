"""
Day 1: load the Olist CSV files into Postgres (schema: source).

This Postgres database stands in for the "on-prem database" in the EDW
architecture. Later days extract from it incrementally into S3.

Usage:
    python ingestion/load_olist_to_postgres.py
"""

import logging
import os
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger("load_olist")

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
SCHEMA = "source"
CHUNK_SIZE = 10_000

# Read from environment so no credentials live in code (good habit for interviews)
PG_URL = os.getenv(
    "PG_URL",
    "postgresql+psycopg2://retail:retail_local_only@localhost:5432/retailflow",
)

# Columns that should be real timestamps instead of text
DATE_COLUMNS = {
    "orders": [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "order_items": ["shipping_limit_date"],
    "order_reviews": ["review_creation_date", "review_answer_timestamp"],
}


def table_name_from_file(path: Path) -> str:
    """olist_order_items_dataset.csv -> order_items"""
    name = path.stem
    name = name.removeprefix("olist_").removesuffix("_dataset")
    return name


def load_file(engine, path: Path) -> int:
    table = table_name_from_file(path)
    parse_dates = DATE_COLUMNS.get(table, [])
    start = time.time()
    total = 0

    # Read in chunks so a large file never has to fit in memory at once
    for i, chunk in enumerate(
        pd.read_csv(path, chunksize=CHUNK_SIZE, parse_dates=parse_dates)
    ):
        chunk.to_sql(
            table,
            engine,
            schema=SCHEMA,
            if_exists="replace" if i == 0 else "append",  # rerun-safe: first chunk replaces
            index=False,
            method="multi",
        )
        total += len(chunk)

    log.info("%-35s -> %s.%-30s %8d rows in %.1fs",
             path.name, SCHEMA, table, total, time.time() - start)
    return total


def main() -> None:
    files = sorted(RAW_DIR.glob("*.csv"))
    if not files:
        raise SystemExit(f"No CSV files found in {RAW_DIR}. Download the Olist dataset first.")

    engine = create_engine(PG_URL)
    with engine.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))

    grand_total = 0
    failed = []
    for path in files:
        try:
            grand_total += load_file(engine, path)
        except Exception as exc:  # log and continue; report failures at the end
            log.error("Failed to load %s: %s", path.name, exc)
            failed.append(path.name)

    log.info("Loaded %d files, %d rows total", len(files) - len(failed), grand_total)
    if failed:
        raise SystemExit(f"Failed files: {failed}")


if __name__ == "__main__":
    main()