"""Phase 6 unit tests for plain-Python pre-retrieval and post-LLM guardrails."""

from __future__ import annotations

from backend.config import DISCLAIMER
from backend.guardrails import (
    ADVICE_REFUSAL_TEXT,
    EMPTY_QUESTION_TEXT,
    OFF_TOPIC_REFUSAL_TEXT,
    PERIOD_OVER_30_TEXT,
    PREDICTION_REFUSAL_TEXT,
    THRESHOLD_OUT_OF_RANGE_TEXT,
    SlidingWindowRateLimiter,
    apply_post_llm_guardrails,
    check_pre_retrieval_guardrails,
)


def test_pre_retrieval_fixed_refusals() -> None:
    """Verify exact word-for-word fixed refusal texts."""
    assert check_pre_retrieval_guardrails("   ")["answer"] == EMPTY_QUESTION_TEXT
    assert check_pre_retrieval_guardrails("Predict NAV next week")["answer"] == PREDICTION_REFUSAL_TEXT
    assert check_pre_retrieval_guardrails("Should I buy HDFC Mid Cap?")["answer"] == ADVICE_REFUSAL_TEXT
    assert check_pre_retrieval_guardrails("What is SBI Small Cap NAV?")["answer"] == OFF_TOPIC_REFUSAL_TEXT
    assert check_pre_retrieval_guardrails("Show 60 days change")["answer"] == PERIOD_OVER_30_TEXT
    assert check_pre_retrieval_guardrails("Show change", threshold_pct=15.0)["answer"] == THRESHOLD_OUT_OF_RANGE_TEXT
    assert check_pre_retrieval_guardrails("How did HDFC Mid Cap change this week?") is None


def test_post_llm_guardrails_enforces_disclaimer() -> None:
    """Post-LLM check always attaches the mandatory disclaimer."""
    out = apply_post_llm_guardrails({"type": "explanation", "answer": "NAV is unit price."})
    assert out["disclaimer"] == DISCLAIMER


def test_rate_limiter_20_per_minute() -> None:
    """Sliding window allows 20 requests/min and blocks the 21st."""
    rl = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
    for i in range(20):
        assert rl.allow("user1", now=1000.0 + i) is True
    assert rl.allow("user1", now=1025.0) is False
    assert rl.allow("user1", now=1061.0) is True
