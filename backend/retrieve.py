"""Phase 4: Dual-path retrieval from ChromaDB (exact metadata filters + KB similarity)."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

import chromadb

from backend.config import TRACKED_FUNDS
from backend.embed_store import get_chroma_collection

NO_EXPLANATION_TEXT = "I don't have an explanation for that yet."


def resolve_fund_key(question: str, selected_fund_key: Optional[str] = None) -> Optional[str]:
    """Resolve a tracked fund key using whole-word, case-insensitive alias matching.

    - "HDFC" alone is not a fund name and falls back to `selected_fund_key`.
    - Returns None if no tracked fund matches and no `selected_fund_key` is provided.
    """
    text = question.strip()
    for fund in TRACKED_FUNDS:
        candidates = (fund.display_name,) + fund.aliases
        for alias in candidates:
            pattern = rf"\b{re.escape(alias)}\b"
            if re.search(pattern, text, flags=re.IGNORECASE):
                return fund.key
    return selected_fund_key


def retrieve_nav_records(
    collection: chromadb.Collection,
    fund_key: str,
    window_days: int = 30,
    include_anchor: bool = True,
) -> List[Dict[str, str]]:
    """Retrieve NAV records for `fund_key` using exact metadata filters (never similarity)."""
    res = collection.get(
        where={"$and": [{"record_type": "nav"}, {"fund_key": fund_key}]},
        include=["metadatas"],
    )
    metadatas = res.get("metadatas") or []
    if not metadatas:
        return []

    sorted_rows = sorted(metadatas, key=lambda m: m["date"])
    latest_date = date.fromisoformat(sorted_rows[-1]["date"])
    window_start = latest_date - timedelta(days=window_days)

    in_window = [m for m in sorted_rows if date.fromisoformat(m["date"]) >= window_start]
    if include_anchor:
        before_window = [m for m in sorted_rows if date.fromisoformat(m["date"]) < window_start]
        if before_window:
            return [before_window[-1]] + in_window
    return in_window


def retrieve_kb_chunks(
    collection: chromadb.Collection,
    question: str,
    top_k: int = 5,
    max_distance: float = 0.85,
) -> Dict[str, Any]:
    """Retrieve knowledge-base chunks via filtered vector similarity search.

    Returns top_k matches with distances/scores and `matched=False` +
    `NO_EXPLANATION_TEXT` when nothing passes `max_distance`.
    """
    res = collection.query(
        query_texts=[question],
        n_results=top_k,
        where={"record_type": "kb"},
        include=["documents", "metadatas", "distances"],
    )
    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]

    matches: List[Dict[str, Any]] = []
    for doc, meta, dist in zip(docs, metas, dists):
        similarity = round(1.0 / (1.0 + float(dist)), 4)
        matches.append(
            {
                "topic": meta.get("topic", ""),
                "source_file": meta.get("source_file", ""),
                "distance": round(float(dist), 4),
                "similarity_score": similarity,
                "text": doc,
            }
        )

    if not matches or matches[0]["distance"] > max_distance:
        return {
            "matched": False,
            "message": NO_EXPLANATION_TEXT,
            "matches": matches,
        }

    return {
        "matched": True,
        "best_match": matches[0],
        "matches": matches,
    }


if __name__ == "__main__":
    col = get_chroma_collection()
    test_questions = [
        "What is NAV?",
        "What does HDFC Defence invest in?",
        "How do I bake a chocolate cake?",
    ]
    for q in test_questions:
        print(f"\n=== Question: {q} ===")
        result = retrieve_kb_chunks(col, q, top_k=5, max_distance=0.85)
        print(f"Matched: {result['matched']}")
        if not result["matched"]:
            print(f"Fallback: {result['message']}")
        for idx, m in enumerate(result["matches"], start=1):
            print(
                f"  {idx}. topic={m['topic']!r} | source={m['source_file']} "
                f"| distance={m['distance']} | score={m['similarity_score']}"
            )
