"""
Day 2: extract BRL exchange rates from a free public API and land the raw JSON.

Source: Frankfurter API (European Central Bank rates, free, no API key).
Olist prices are in BRL, so later we convert revenue to USD / INR in dbt.

Output (one file per date, overwritten on rerun = idempotent):
    data/landing/rates/dt=YYYY-MM-DD/rates_BRL.json

Usage:
    python ingestion/api_extract.py                      # latest rates
    python ingestion/api_extract.py --date 2018-05-14    # one historical date
    python ingestion/api_extract.py --start 2018-01-01 --end 2018-01-31   # a range
"""

import argparse
import json
import logging
import os
import random
import time
from datetime import date, timedelta
from pathlib import Path

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
log = logging.getLogger("api_extract")

BASE_URL = os.getenv("RATES_API_URL", "https://api.frankfurter.app")
BASE_CCY = "BRL"
TARGETS = "USD,EUR,INR"
LANDING = Path(__file__).resolve().parent.parent / "data" / "landing" / "rates"

MAX_RETRIES = 4
TIMEOUT_S = 10
RETRY_STATUS = {429, 500, 502, 503, 504}  # worth retrying; other 4xx are our fault


class ExtractError(Exception):
    """Raised when the API cannot be read after all retries."""


def get_with_retry(url: str, params: dict) -> dict:
    """GET with timeout, exponential backoff and jitter.

    Retries: connection errors, timeouts, 429 and 5xx.
    Does not retry: other 4xx (bad request, not found) because retrying won't fix them.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, params=params, timeout=TIMEOUT_S)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code not in RETRY_STATUS:
                raise ExtractError(f"Non-retryable HTTP {resp.status_code}: {resp.text[:200]}")
            reason = f"HTTP {resp.status_code}"
        except (requests.ConnectionError, requests.Timeout) as exc:
            reason = type(exc).__name__

        if attempt == MAX_RETRIES:
            raise ExtractError(f"Gave up after {MAX_RETRIES} attempts ({reason}) for {url}")

        wait = 2 ** (attempt - 1) + random.uniform(0, 0.5)  # 1s, 2s, 4s (+ jitter)
        log.warning("Attempt %d/%d failed (%s). Retrying in %.1fs", attempt, MAX_RETRIES, reason, wait)
        time.sleep(wait)

    raise ExtractError("unreachable")  # keeps type checkers happy


def validate(payload: dict) -> None:
    """Fail fast if the API changed shape. Cheap checks catch silent breakage."""
    for key in ("base", "date", "rates"):
        if key not in payload:
            raise ExtractError(f"Response missing '{key}': {payload}")
    if payload["base"] != BASE_CCY:
        raise ExtractError(f"Expected base {BASE_CCY}, got {payload['base']}")
    if not payload["rates"]:
        raise ExtractError("Empty rates in response")


def land(payload: dict, run_date: str) -> Path:
    """Write raw JSON to a date partition. Write to a temp file then rename,
    so a crash never leaves a half-written file for the next step to pick up."""
    out_dir = LANDING / f"dt={run_date}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"rates_{BASE_CCY}.json"
    tmp_file = out_file.with_suffix(".json.tmp")

    record = {
        "extracted_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source_url": BASE_URL,
        "payload": payload,  # keep the raw response untouched
    }
    tmp_file.write_text(json.dumps(record, indent=2), encoding="utf-8")
    os.replace(tmp_file, out_file)  # atomic on the same filesystem
    return out_file


def extract_one(run_date: str | None) -> Path:
    endpoint = run_date or "latest"
    payload = get_with_retry(f"{BASE_URL}/{endpoint}", {"from": BASE_CCY, "to": TARGETS})
    validate(payload)
    # The API returns the last business day for weekends/holidays; partition by what we asked for
    out = land(payload, run_date or payload["date"])
    log.info("Landed %s (rate date %s) -> %s", endpoint, payload["date"], out)
    return out


def date_range(start: str, end: str):
    d, last = date.fromisoformat(start), date.fromisoformat(end)
    while d <= last:
        yield d.isoformat()
        d += timedelta(days=1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract BRL exchange rates")
    parser.add_argument("--date", help="single date YYYY-MM-DD (default: latest)")
    parser.add_argument("--start", help="range start YYYY-MM-DD")
    parser.add_argument("--end", help="range end YYYY-MM-DD")
    args = parser.parse_args()

    if args.start and args.end:
        dates = list(date_range(args.start, args.end))
    else:
        dates = [args.date]

    failed = []
    for d in dates:
        try:
            extract_one(d)
        except ExtractError as exc:
            log.error("Failed for %s: %s", d or "latest", exc)
            failed.append(d or "latest")

    log.info("Done: %d ok, %d failed", len(dates) - len(failed), len(failed))
    if failed:
        raise SystemExit(1)  # non-zero exit so Airflow marks the task failed later


if __name__ == "__main__":
    main()