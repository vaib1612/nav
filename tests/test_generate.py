"""Phase 5 unit tests for Decimal formatting, templates, and Groq fallback (100% offline)."""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

from backend.config import DISCLAIMER
from backend.generate import (
    MINUS_SIGN,
    format_inr,
    format_pct,
    generate_explanation_answer,
    generate_numeric_answer,
)
from backend.retrieve import NO_EXPLANATION_TEXT


def test_format_inr_and_pct_indian_grouping() -> None:
    """Verify 4-decimal Indian grouping, 2-decimal signed %, and Unicode minus."""
    assert format_inr(Decimal("2438.9620")) == "\u20b9 2,438.9620"
    assert format_inr(Decimal("-0.9610"), signed=True) == f"{MINUS_SIGN}\u20b9 0.9610"
    assert format_pct(Decimal("1.434")) == "+1.43%"
    assert format_pct(Decimal("-0.184")) == f"{MINUS_SIGN}0.18%"


def test_generate_numeric_answer_exact_template() -> None:
    """Verify deterministic Decimal math and mandatory fields."""
    records = [
        {"date": "2026-11-30", "nav_text": "234.4920"},
        {"date": "2026-12-07", "nav_text": "233.5310"},
    ]
    res = generate_numeric_answer("HDFC Mid Cap", records)
    assert res["type"] == "numeric"
    assert f"{MINUS_SIGN}0.41%" in res["answer"]
    assert f"{MINUS_SIGN}\u20b9 0.9610" in res["answer"]
    assert res["date_range"] == "Date range: 30 Nov 2026 - 07 Dec 2026"
    assert res["calculation"]["start_nav"] == "234.4920"
    assert res["disclaimer"] == DISCLAIMER


def test_generate_explanation_groq_mock_and_fallback(monkeypatch) -> None:
    """Verify Groq free-tier call works with mock and falls back cleanly on error."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    kb_hit = {
        "matched": True,
        "best_match": {
            "text": "NAV is the per-unit price of a mutual fund.",
            "source_file": "mutual_fund_basics.md",
        },
    }

    # Fallback when no API key
    fb = generate_explanation_answer("What is NAV?", kb_hit)
    assert fb["model"] == "deterministic_fallback"
    assert fb["source_file"] == "mutual_fund_basics.md"
    assert fb["disclaimer"] == DISCLAIMER

    # Mocked Groq client
    class _MockCompletions:
        def create(self, **kwargs):
            assert kwargs["model"] == "openai/gpt-oss-20b"
            assert kwargs["temperature"] == 0.2
            assert kwargs["max_tokens"] == 500
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="NAV is unit price."))]
            )

    mock_groq = SimpleNamespace(chat=SimpleNamespace(completions=_MockCompletions()))
    ok = generate_explanation_answer("What is NAV?", kb_hit, groq_client=mock_groq)
    assert ok["model"] == "openai/gpt-oss-20b"
    assert ok["answer"] == "NAV is unit price."

    # Miss returns fixed refusal
    miss = generate_explanation_answer("Bake cake?", {"matched": False})
    assert miss["answer"] == NO_EXPLANATION_TEXT
