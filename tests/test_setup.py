"""Phase 0 setup smoke tests (100% offline)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import DISCLAIMER, TRACKED_FUNDS
from backend.main import app


def test_tracked_funds_count_and_codes() -> None:
    """Verify the five fixed HDFC scheme codes are configured."""
    assert len(TRACKED_FUNDS) == 5
    codes = [fund.scheme_code for fund in TRACKED_FUNDS]
    assert codes == ["151750", "118955", "118989", "119016", "130503"]


def test_health_endpoint() -> None:
    """Verify FastAPI /health responds with ok and mandatory disclaimer."""
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["tracked_funds"] == 5
    assert data["disclaimer"] == DISCLAIMER


def test_no_sql_db_files() -> None:
    """Verify no .db files exist in the workspace."""
    repo_root = Path(__file__).resolve().parent.parent
    db_files = [
        p for p in repo_root.rglob("*.db")
        if ".venv" not in p.parts
    ]
    assert db_files == []
