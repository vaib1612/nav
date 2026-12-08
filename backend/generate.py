"""Phase 5: Deterministic Decimal calculations, fixed templates, and Groq free-tier generation."""

from __future__ import annotations

import os
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from backend.config import DISCLAIMER
from backend.retrieve import NO_EXPLANATION_TEXT

GROQ_MODEL = "openai/gpt-oss-20b"
GROQ_TEMPERATURE = 0.2
GROQ_MAX_TOKENS = 500
MINUS_SIGN = "\u2212"  # True Unicode minus sign

SYSTEM_PROMPT = (
    "You are NAVWatch, a strict retrieval-grounded mutual fund assistant.\n"
    "Rules:\n"
    "1. Answer ONLY using facts present in the RETRIEVED_CONTEXT.\n"
    "2. Never invent, predict, or modify any numbers, dates, or fund names.\n"
    "3. Never give buy, sell, hold, or ranking advice.\n"
    f"4. If RETRIEVED_CONTEXT is empty or does not answer the question, reply exactly:\n"
    f"   \"{NO_EXPLANATION_TEXT}\"\n"
    f"5. Always end with: \"{DISCLAIMER}\""
)


def format_indian_grouping(integer_part: str) -> str:
    """Format an integer string with Indian digit grouping (e.g., 2,43,896)."""
    if len(integer_part) <= 3:
        return integer_part
    last_three = integer_part[-3:]
    rest = integer_part[:-3]
    groups: List[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    return ",".join(reversed(groups)) + "," + last_three


def format_inr(value: Decimal, signed: bool = False) -> str:
    """Format a Decimal as ₹ with 4 decimal places, Indian grouping, and true minus."""
    quantized = value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    is_neg = quantized < Decimal("0")
    abs_val = abs(quantized)
    int_str, frac_str = f"{abs_val:.4f}".split(".")
    grouped = format_indian_grouping(int_str)
    if is_neg:
        return f"{MINUS_SIGN}\u20b9 {grouped}.{frac_str}"
    if signed and quantized > Decimal("0"):
        return f"+\u20b9 {grouped}.{frac_str}"
    return f"\u20b9 {grouped}.{frac_str}"


def format_pct(value: Decimal) -> str:
    """Format a Decimal percentage to 2 decimal places with explicit sign and true minus."""
    quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if quantized < Decimal("0"):
        return f"{MINUS_SIGN}{abs(quantized):.2f}%"
    return f"+{quantized:.2f}%"


def format_display_date(iso_date: str) -> str:
    """Format ISO YYYY-MM-DD as '04 Dec 2026'."""
    return date.fromisoformat(iso_date).strftime("%d %b %Y")


def generate_numeric_answer(display_name: str, records: List[Dict[str, str]]) -> Dict[str, Any]:
    """Compute exact period change in Python Decimal and format fixed template."""
    if len(records) < 2:
        raise ValueError("At least 2 NAV records are required to compute a change.")

    start_rec = records[0]
    end_rec = records[-1]
    start_nav = Decimal(start_rec["nav_text"])
    end_nav = Decimal(end_rec["nav_text"])

    diff_rs = end_nav - start_nav
    diff_pct = (diff_rs / start_nav) * Decimal("100")

    direction = "went up" if diff_rs >= Decimal("0") else "went down"
    start_date_str = format_display_date(start_rec["date"])
    end_date_str = format_display_date(end_rec["date"])

    answer = (
        f"{display_name}: NAV {direction} by {format_pct(diff_pct)} "
        f"({format_inr(diff_rs, signed=True)}). "
        f"From {format_inr(start_nav)} on {start_date_str} "
        f"to {format_inr(end_nav)} on {end_date_str}."
    )
    date_range = f"Date range: {start_date_str} - {end_date_str}"
    calculation = {
        "formula": "((end_nav - start_nav) / start_nav) * 100",
        "start_date": start_rec["date"],
        "start_nav": start_rec["nav_text"],
        "end_date": end_rec["date"],
        "end_nav": end_rec["nav_text"],
        "change_rs": f"{diff_rs:.4f}",
        "change_pct": f"{diff_pct:.2f}",
    }

    return {
        "type": "numeric",
        "answer": answer,
        "date_range": date_range,
        "calculation": calculation,
        "disclaimer": DISCLAIMER,
    }


def generate_explanation_answer(
    question: str,
    kb_result: Dict[str, Any],
    groq_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """Generate a knowledge-base explanation using Groq free tier with deterministic fallback."""
    if not kb_result.get("matched"):
        return {
            "type": "refusal",
            "answer": NO_EXPLANATION_TEXT,
            "disclaimer": DISCLAIMER,
        }

    best = kb_result["best_match"]
    context_text = best["text"]
    source_file = best["source_file"]

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    client = groq_client
    if client is None and api_key:
        try:
            from groq import Groq

            client = Groq(api_key=api_key)
        except Exception:
            client = None

    if client is not None:
        try:
            completion = client.chat.completions.create(
                model=GROQ_MODEL,
                temperature=GROQ_TEMPERATURE,
                max_tokens=GROQ_MAX_TOKENS,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"RETRIEVED_CONTEXT:\n{context_text}\n\nQuestion: {question}",
                    },
                ],
            )
            llm_text = (completion.choices[0].message.content or "").strip()
            if llm_text:
                return {
                    "type": "explanation",
                    "answer": llm_text,
                    "source_file": source_file,
                    "model": GROQ_MODEL,
                    "disclaimer": DISCLAIMER,
                }
        except Exception:
            pass

    # Deterministic fallback when GROQ_API_KEY is unset, offline, or rate-limited (429)
    return {
        "type": "explanation",
        "answer": context_text,
        "source_file": source_file,
        "model": "deterministic_fallback",
        "disclaimer": DISCLAIMER,
    }


if __name__ == "__main__":
    from backend.embed_store import get_chroma_collection
    from backend.retrieve import retrieve_kb_chunks, retrieve_nav_records

    col = get_chroma_collection()

    print("=== Scenario 1: Numeric NAV Change (HDFC Mid Cap) ===")
    nav_rows = retrieve_nav_records(col, fund_key="hdfc_mid_cap", window_days=30, include_anchor=False)
    num_resp = generate_numeric_answer("HDFC Mid Cap", nav_rows)
    print(num_resp["answer"])
    print(num_resp["date_range"])
    print("Show calculation:", num_resp["calculation"])
    print(num_resp["disclaimer"])

    print("\n=== Scenario 2: Knowledge Base Explanation (What is NAV?) ===")
    kb_res = retrieve_kb_chunks(col, "What is NAV?", top_k=3)
    exp_resp = generate_explanation_answer("What is NAV?", kb_res)
    print(f"Model used: {exp_resp['model']}")
    print(exp_resp["answer"])
    print(f"Source: {exp_resp['source_file']}")
    print(exp_resp["disclaimer"])
