"""Phase 1: Load and clean official AMFI NAV data from MFapi.in."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import httpx

from backend.config import TRACKED_FUNDS, FundConfig

logger = logging.getLogger(__name__)

MFAPI_BASE_URL = "https://api.mfapi.in/mf"
REQUEST_TIMEOUT_SECONDS = 15.0
RETRY_BACKOFF_SECONDS = (5, 15, 45)
DEFAULT_PROCESSED_PATH = Path("data/processed/nav_cleaned.json")


@dataclass(frozen=True)
class NavRecord:
    """Cleaned, exact-text NAV record."""

    fund_key: str
    display_name: str
    scheme_code: str
    date: str  # ISO YYYY-MM-DD
    nav_text: str  # Exact Decimal-validated string (never float)


def parse_mfapi_date(raw_date: str) -> Optional[date]:
    """Parse MFapi.in DD-MM-YYYY date string into a date object."""
    try:
        return datetime.strptime(raw_date.strip(), "%d-%m-%Y").date()
    except (ValueError, AttributeError):
        return None


def validate_nav_text(raw_nav: str) -> Optional[str]:
    """Validate that raw_nav is a strictly positive Decimal and return exact text."""
    if not isinstance(raw_nav, str):
        return None
    cleaned = raw_nav.strip()
    if not cleaned:
        return None
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not value.is_finite() or value <= Decimal("0"):
        return None
    return cleaned


def fetch_fund_history(
    scheme_code: str,
    client: Optional[httpx.Client] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> List[dict]:
    """Fetch raw NAV history from MFapi.in with 15s timeout and 3 retries."""
    url = f"{MFAPI_BASE_URL}/{scheme_code}"
    owns_client = client is None
    http_client = client or httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS)

    try:
        last_exc: Optional[Exception] = None
        for attempt in range(len(RETRY_BACKOFF_SECONDS) + 1):
            try:
                response = http_client.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
                response.raise_for_status()
                payload = response.json()
                data = payload.get("data", [])
                if not isinstance(data, list):
                    raise ValueError(f"Unexpected MFapi.in payload for {scheme_code}")
                return data
            except Exception as exc:
                last_exc = exc
                if attempt < len(RETRY_BACKOFF_SECONDS):
                    delay = RETRY_BACKOFF_SECONDS[attempt]
                    logger.warning(
                        "MFapi.in fetch failed for %s (attempt %d): %s; retrying in %ds",
                        scheme_code,
                        attempt + 1,
                        exc,
                        delay,
                    )
                    sleep_fn(delay)
        raise RuntimeError(f"MFapi.in fetch failed for {scheme_code} after retries: {last_exc}")
    finally:
        if owns_client:
            http_client.close()


def clean_fund_rows(
    fund: FundConfig,
    raw_rows: List[dict],
    latest_stored_date: Optional[date] = None,
    window_days: int = 30,
) -> List[NavRecord]:
    """Clean, deduplicate, and window raw MFapi.in rows for one fund.

    - Drops malformed dates, non-numeric/zero/negative NAVs, and duplicate dates.
    - On initial load (latest_stored_date is None), keeps the trailing `window_days`
      calendar days relative to the latest valid NAV date, plus 1 anchor record
      immediately preceding that window.
    - On incremental load, keeps only dates strictly after `latest_stored_date`.
    """
    valid_by_date: Dict[date, str] = {}
    for row in raw_rows:
        if not isinstance(row, dict):
            continue
        parsed_date = parse_mfapi_date(str(row.get("date", "")))
        if parsed_date is None:
            logger.warning("Dropping malformed date row for %s: %r", fund.scheme_code, row)
            continue
        nav_text = validate_nav_text(str(row.get("nav", "")))
        if nav_text is None:
            logger.warning("Dropping invalid NAV row for %s on %s: %r", fund.scheme_code, parsed_date, row)
            continue
        if parsed_date in valid_by_date:
            logger.debug("Skipping duplicate date %s for %s", parsed_date, fund.scheme_code)
            continue
        valid_by_date[parsed_date] = nav_text

    if not valid_by_date:
        return []

    sorted_dates = sorted(valid_by_date.keys())

    if latest_stored_date is not None:
        selected_dates = [d for d in sorted_dates if d > latest_stored_date]
    else:
        latest_date = sorted_dates[-1]
        window_start = latest_date - timedelta(days=window_days)
        in_window = [d for d in sorted_dates if d >= window_start]
        before_window = [d for d in sorted_dates if d < window_start]
        anchor = [before_window[-1]] if before_window else []
        selected_dates = anchor + in_window

    return [
        NavRecord(
            fund_key=fund.key,
            display_name=fund.display_name,
            scheme_code=fund.scheme_code,
            date=d.isoformat(),
            nav_text=valid_by_date[d],
        )
        for d in selected_dates
    ]


def load_existing_records(output_path: Path) -> List[NavRecord]:
    """Load previously cleaned records from JSON if present."""
    if not output_path.exists():
        return []
    raw = json.loads(output_path.read_text(encoding="utf-8"))
    return [NavRecord(**item) for item in raw]


def run_ingestion(
    output_path: Path = DEFAULT_PROCESSED_PATH,
    fetcher: Callable[[str], List[dict]] = fetch_fund_history,
    window_days: int = 30,
) -> Tuple[List[NavRecord], Dict[str, str]]:
    """Run Phase 1 ingestion across all 5 tracked funds and persist to JSON."""
    existing = load_existing_records(output_path)
    existing_keys = {(r.fund_key, r.date) for r in existing}

    latest_by_fund: Dict[str, date] = {}
    for rec in existing:
        rec_date = date.fromisoformat(rec.date)
        prev = latest_by_fund.get(rec.fund_key)
        if prev is None or rec_date > prev:
            latest_by_fund[rec.fund_key] = rec_date

    new_records: List[NavRecord] = []
    errors: Dict[str, str] = {}

    for fund in TRACKED_FUNDS:
        try:
            raw_rows = fetcher(fund.scheme_code)
            cleaned = clean_fund_rows(
                fund=fund,
                raw_rows=raw_rows,
                latest_stored_date=latest_by_fund.get(fund.key),
                window_days=window_days,
            )
            for rec in cleaned:
                if (rec.fund_key, rec.date) not in existing_keys:
                    existing_keys.add((rec.fund_key, rec.date))
                    new_records.append(rec)
        except Exception as exc:
            logger.error("Failed to ingest %s (%s): %s", fund.display_name, fund.scheme_code, exc)
            errors[fund.key] = str(exc)

    all_records = existing + new_records
    all_records.sort(key=lambda r: (r.fund_key, r.date))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps([asdict(r) for r in all_records], indent=2),
        encoding="utf-8",
    )
    return all_records, errors


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    records, errs = run_ingestion()
    print(f"Total cleaned rows saved: {len(records)}")
    if errs:
        print(f"Errors: {errs}")
    print("Sample rows:")
    for row in records[:5]:
        print(asdict(row))
