"""FastAPI application entrypoint for NAVWatch."""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.config import DISCLAIMER, TRACKED_FUNDS
from backend.embed_store import get_chroma_collection
from backend.generate import (
    format_display_date,
    format_inr,
    format_pct,
    generate_explanation_answer,
    generate_numeric_answer,
)
from backend.guardrails import (
    OFF_TOPIC_REFUSAL_TEXT,
    SlidingWindowRateLimiter,
    apply_post_llm_guardrails,
    check_pre_retrieval_guardrails,
)
from backend.retrieve import resolve_fund_key, retrieve_kb_chunks, retrieve_nav_records

UI_INDEX_PATH = Path("ui/index.html")

app = FastAPI(title="NAVWatch API", version="0.2.0")
rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)

_NUMERIC_HINTS_RE = re.compile(
    r"\b(nav|change|changed|return|returns|week|month|days?|up|down|moved|high|low|latest|price|value)\b",
    re.IGNORECASE,
)
_EXPLANATION_HINTS_RE = re.compile(
    r"\b(what is|what does|explain|meaning|mean|invest in|definition|how does)\b",
    re.IGNORECASE,
)


class AskRequest(BaseModel):
    """Request body for POST /api/ask."""

    question: str
    selected_scheme_code: Optional[str] = "118989"
    threshold_pct: float = 1.0


def _scheme_code_to_fund_key(scheme_code: Optional[str]) -> str:
    for fund in TRACKED_FUNDS:
        if fund.scheme_code == scheme_code:
            return fund.key
    return "hdfc_mid_cap"


def _fund_by_key(fund_key: str):
    for fund in TRACKED_FUNDS:
        if fund.key == fund_key:
            return fund
    return None


@app.get("/")
def serve_ui() -> FileResponse:
    """Serve the Google Stitch single-page UI."""
    if not UI_INDEX_PATH.exists():
        raise HTTPException(status_code=404, detail="ui/index.html not found")
    return FileResponse(UI_INDEX_PATH, media_type="text/html")


@app.get("/health")
def health_check() -> dict:
    """Return service health and tracked fund count."""
    return {
        "status": "ok",
        "tracked_funds": len(TRACKED_FUNDS),
        "disclaimer": DISCLAIMER,
    }


@app.get("/api/funds")
def list_funds() -> Dict[str, Any]:
    """Return all 5 tracked funds in fixed order with latest NAV and 1-day change."""
    col = get_chroma_collection()
    funds_payload: List[Dict[str, Any]] = []

    for fund in TRACKED_FUNDS:
        rows = retrieve_nav_records(col, fund_key=fund.key, window_days=30, include_anchor=False)
        latest_nav_fmt = "N/A"
        latest_date_fmt = "N/A"
        change_pct_fmt = "0.00%"
        is_positive = True

        if rows:
            latest = rows[-1]
            latest_nav = Decimal(latest["nav_text"])
            latest_nav_fmt = format_inr(latest_nav)
            latest_date_fmt = format_display_date(latest["date"])
            if len(rows) >= 2:
                prev_nav = Decimal(rows[-2]["nav_text"])
                pct = ((latest_nav - prev_nav) / prev_nav) * Decimal("100")
                change_pct_fmt = format_pct(pct)
                is_positive = pct >= Decimal("0")

        funds_payload.append(
            {
                "key": fund.key,
                "display_name": fund.display_name,
                "scheme_code": fund.scheme_code,
                "official_name": fund.official_name,
                "latest_nav": latest_nav_fmt,
                "latest_date": latest_date_fmt,
                "change_1d_pct": change_pct_fmt,
                "is_positive": is_positive,
                "groww_url": fund.groww_url,
            }
        )

    return {"funds": funds_payload, "disclaimer": DISCLAIMER}


@app.post("/api/ask")
def ask_question(payload: AskRequest, request: Request) -> Dict[str, Any]:
    """Answer a user question with guardrails, dual-path retrieval, and exact math."""
    client_ip = request.client.host if request.client else "anonymous"
    if not rate_limiter.allow(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded (20 requests/min).")

    refusal = check_pre_retrieval_guardrails(
        question=payload.question,
        threshold_pct=payload.threshold_pct,
    )
    if refusal is not None:
        return apply_post_llm_guardrails(refusal)

    col = get_chroma_collection()
    selected_key = _scheme_code_to_fund_key(payload.selected_scheme_code)
    fund_key = resolve_fund_key(payload.question, selected_fund_key=selected_key)

    is_explanation = bool(_EXPLANATION_HINTS_RE.search(payload.question)) and not bool(
        re.search(r"\b(change|changed|return|returns|week|month|days?)\b", payload.question, re.IGNORECASE)
    )

    if is_explanation:
        kb_res = retrieve_kb_chunks(col, payload.question, top_k=5)
        resp = generate_explanation_answer(payload.question, kb_res)
        return apply_post_llm_guardrails(resp)

    fund = _fund_by_key(fund_key or "")
    if fund is None:
        return apply_post_llm_guardrails(
            {"type": "refusal", "answer": OFF_TOPIC_REFUSAL_TEXT, "disclaimer": DISCLAIMER}
        )

    window_days = 7 if re.search(r"\bthis week\b|\bweek\b", payload.question, re.IGNORECASE) else 30
    nav_rows = retrieve_nav_records(col, fund_key=fund.key, window_days=window_days, include_anchor=False)
    if len(nav_rows) < 2:
        return apply_post_llm_guardrails(
            {"type": "refusal", "answer": OFF_TOPIC_REFUSAL_TEXT, "disclaimer": DISCLAIMER}
        )

    resp = generate_numeric_answer(fund.display_name, nav_rows)
    return apply_post_llm_guardrails(resp)
