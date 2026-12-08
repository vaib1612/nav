"""Phase 7 end-to-end API & UI integration tests (100% offline)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.config import DISCLAIMER
from backend.guardrails import PREDICTION_REFUSAL_TEXT
from backend.main import app


def test_serve_ui_index() -> None:
    """GET / serves the Stitch ui/index.html."""
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert "NAVWatch" in resp.text


def test_api_funds_returns_five_funds() -> None:
    """GET /api/funds returns all 5 tracked funds in fixed order."""
    client = TestClient(app)
    resp = client.get("/api/funds")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["funds"]) == 5
    assert [f["scheme_code"] for f in data["funds"]] == [
        "151750",
        "118955",
        "118989",
        "119016",
        "130503",
    ]
    assert data["disclaimer"] == DISCLAIMER


def test_api_ask_numeric_explanation_and_refusal() -> None:
    """POST /api/ask handles numeric, explanation, and guardrail-refusal queries."""
    client = TestClient(app)

    # 1. Numeric query
    num_resp = client.post(
        "/api/ask",
        json={"question": "How has HDFC Mid Cap changed this week?", "selected_scheme_code": "118989"},
    )
    assert num_resp.status_code == 200
    num_data = num_resp.json()
    assert num_data["type"] == "numeric"
    assert "HDFC Mid Cap:" in num_data["answer"]
    assert "calculation" in num_data
    assert num_data["disclaimer"] == DISCLAIMER

    # 2. Explanation query
    exp_resp = client.post(
        "/api/ask",
        json={"question": "What is NAV?", "selected_scheme_code": "118989"},
    )
    assert exp_resp.status_code == 200
    exp_data = exp_resp.json()
    assert exp_data["type"] == "explanation"
    assert exp_data["source_file"] == "mutual_fund_basics.md"
    assert exp_data["disclaimer"] == DISCLAIMER

    # 3. Guardrail refusal
    ref_resp = client.post(
        "/api/ask",
        json={"question": "Predict HDFC Mid Cap NAV next week", "selected_scheme_code": "118989"},
    )
    assert ref_resp.status_code == 200
    ref_data = ref_resp.json()
    assert ref_data["type"] == "refusal"
    assert ref_data["answer"] == PREDICTION_REFUSAL_TEXT
    assert ref_data["disclaimer"] == DISCLAIMER
