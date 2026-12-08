"""Phase 1 unit tests for MFapi.in loading and cleaning (100% offline)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import List

from backend.config import TRACKED_FUNDS
from backend.ingest import clean_fund_rows, run_ingestion


def _make_raw_rows(end_date: date, days: int = 40) -> List[dict]:
    rows = []
    for i in range(days):
        d = end_date - timedelta(days=i)
        rows.append({"date": d.strftime("%d-%m-%Y"), "nav": f"{100 + i * 0.25:.4f}"})
    return rows


def test_clean_fund_rows_initial_window_and_anchor() -> None:
    """Initial load keeps 30-day window plus 1 anchor record and drops bad rows."""
    fund = TRACKED_FUNDS[0]
    end = date(2026, 12, 7)
    raw = _make_raw_rows(end, days=40)
    # Inject bad rows and a duplicate
    raw.extend([
        {"date": "bad-date", "nav": "123.4500"},
        {"date": "06-12-2026", "nav": "0"},
        {"date": "05-12-2026", "nav": "-12.34"},
        {"date": "04-12-2026", "nav": "N/A"},
        {"date": "07-12-2026", "nav": "999.9999"},  # duplicate date
    ])

    cleaned = clean_fund_rows(fund, raw, latest_stored_date=None, window_days=30)
    # 31 days in [end-30, end] + 1 anchor = 32 records
    assert len(cleaned) == 32
    assert cleaned[0].date == (end - timedelta(days=31)).isoformat()
    assert cleaned[-1].date == end.isoformat()
    assert cleaned[-1].nav_text == "100.0000"


def test_run_ingestion_idempotent_and_partial_failure(tmp_path: Path) -> None:
    """Re-running adds 0 duplicates and single-fund failure does not block others."""
    out_file = tmp_path / "nav_cleaned.json"
    end = date(2026, 12, 7)

    def mock_fetcher(scheme_code: str) -> List[dict]:
        if scheme_code == "151750":
            raise RuntimeError("Simulated MFapi.in timeout")
        return _make_raw_rows(end, days=35)

    records_1, errors_1 = run_ingestion(output_path=out_file, fetcher=mock_fetcher)
    assert "hdfc_defence" in errors_1
    assert len(errors_1) == 1
    # 4 funds * 32 records = 128
    assert len(records_1) == 128

    # Second run with same data adds 0 new records
    records_2, _ = run_ingestion(output_path=out_file, fetcher=mock_fetcher)
    assert len(records_2) == 128
