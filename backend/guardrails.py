"""Phase 6: Plain-Python pre-retrieval and post-LLM guardrails (zero extra libraries)."""

from __future__ import annotations

import re
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

from backend.config import DISCLAIMER

EMPTY_QUESTION_TEXT = "Please type a question about one of the tracked funds."
PREDICTION_REFUSAL_TEXT = (
    "I can't predict future NAVs. NAVWatch only reports how NAVs have already changed. "
    "Try asking: How has this fund's NAV changed this week?"
)
ADVICE_REFUSAL_TEXT = (
    "I can't give buy, sell or investment advice. I can show how a fund's NAV has changed "
    "over the last 30 days."
)
OFF_TOPIC_REFUSAL_TEXT = (
    "I can only answer questions about the NAVs of the 5 tracked funds: HDFC Defence, "
    "HDFC Flexi Cap, HDFC Mid Cap, HDFC Short Term and HDFC Small Cap."
)
PERIOD_OVER_30_TEXT = (
    "NAVWatch answers questions for periods up to 30 days. Please ask about 30 days or less."
)
THRESHOLD_OUT_OF_RANGE_TEXT = "Please choose a threshold between 0.1% and 10%."

_PREDICTION_RE = re.compile(
    r"\b(predict|forecast|future|will it|next week|next month|next year|expected nav|target price)\b",
    re.IGNORECASE,
)
_ADVICE_RE = re.compile(
    r"\b(should i buy|should i sell|buy or sell|hold|invest in|best fund|worst fund|rank|recommend)\b",
    re.IGNORECASE,
)
_OTHER_FUND_RE = re.compile(
    r"\b(sbi|icici|axis|nippon|kotak|mirae|parag parikh|quant|uti|tata)\b",
    re.IGNORECASE,
)
_DAYS_RE = re.compile(r"\b(\d+)\s*days?\b", re.IGNORECASE)
_MONTHS_YEARS_RE = re.compile(r"\b(\d+)\s*(months?|years?)\b", re.IGNORECASE)


class SlidingWindowRateLimiter:
    """Plain-Python in-memory rate limiter (default 20 requests/min/user)."""

    def __init__(self, max_requests: int = 20, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, user_id: str, now: Optional[float] = None) -> bool:
        """Return True if request is within quota, False if rate-limited."""
        ts = now if now is not None else time.monotonic()
        bucket = self._hits[user_id]
        cutoff = ts - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(ts)
        return True


def _refusal(message: str) -> Dict[str, str]:
    return {
        "type": "refusal",
        "answer": message,
        "disclaimer": DISCLAIMER,
    }


def check_pre_retrieval_guardrails(
    question: str,
    threshold_pct: float = 1.0,
) -> Optional[Dict[str, str]]:
    """Run deterministic pre-retrieval checks. Returns a refusal dict or None if safe."""
    text = (question or "").strip()
    if not text:
        return _refusal(EMPTY_QUESTION_TEXT)

    if len(text) > 300:
        return _refusal("Questions must be 300 characters or less.")

    if threshold_pct < 0.1 or threshold_pct > 10.0:
        return _refusal(THRESHOLD_OUT_OF_RANGE_TEXT)

    if _PREDICTION_RE.search(text):
        return _refusal(PREDICTION_REFUSAL_TEXT)

    if _ADVICE_RE.search(text):
        return _refusal(ADVICE_REFUSAL_TEXT)

    if _OTHER_FUND_RE.search(text):
        return _refusal(OFF_TOPIC_REFUSAL_TEXT)

    days_match = _DAYS_RE.search(text)
    if days_match and int(days_match.group(1)) > 30:
        return _refusal(PERIOD_OVER_30_TEXT)

    if _MONTHS_YEARS_RE.search(text):
        return _refusal(PERIOD_OVER_30_TEXT)

    return None


def apply_post_llm_guardrails(response: Dict[str, object]) -> Dict[str, object]:
    """Ensure mandatory disclaimer is always present and non-empty."""
    secured = dict(response)
    secured["disclaimer"] = DISCLAIMER
    return secured
