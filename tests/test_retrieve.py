"""Phase 4 unit tests for dual-path retrieval (100% offline)."""

from __future__ import annotations

from typing import List

from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from backend.embed_store import get_chroma_collection
from backend.retrieve import (
    NO_EXPLANATION_TEXT,
    resolve_fund_key,
    retrieve_kb_chunks,
    retrieve_nav_records,
)


class _KeywordDummyEF(EmbeddingFunction[Documents]):
    """Deterministic offline embedding function for retrieval tests."""

    def __call__(self, input: Documents) -> Embeddings:
        vectors: List[List[float]] = []
        for text in input:
            lower = text.lower()
            vectors.append([
                1.0 if "nav" in lower else 0.0,
                1.0 if "defence" in lower else 0.0,
                1.0 if "volatility" in lower else 0.0,
                0.1,
            ])
        return vectors


def test_resolve_fund_key_whole_word_and_hdfc_fallback() -> None:
    """Whole-word matching ignores 'debtor' and 'HDFC' alone uses selected fund."""
    assert resolve_fund_key("What is the mid cap NAV?") == "hdfc_mid_cap"
    assert resolve_fund_key("Who is a debtor?", selected_fund_key="hdfc_defence") == "hdfc_defence"
    assert resolve_fund_key("How is HDFC doing?", selected_fund_key="hdfc_small_cap") == "hdfc_small_cap"


def test_retrieve_nav_records_exact_filter(tmp_path) -> None:
    """Exact metadata filter returns sorted NAV records without similarity search."""
    ef = _KeywordDummyEF()
    col = get_chroma_collection(chroma_dir=tmp_path / "chroma", embedding_fn=ef)
    col.upsert(
        ids=["151750_2026-12-06", "151750_2026-12-07"],
        documents=["NAV 1", "NAV 2"],
        metadatas=[
            {"record_type": "nav", "fund_key": "hdfc_defence", "date": "2026-12-06", "nav_text": "30.0000"},
            {"record_type": "nav", "fund_key": "hdfc_defence", "date": "2026-12-07", "nav_text": "30.5000"},
        ],
    )
    rows = retrieve_nav_records(col, fund_key="hdfc_defence", window_days=30)
    assert [r["date"] for r in rows] == ["2026-12-06", "2026-12-07"]
    assert retrieve_nav_records(col, fund_key="unknown_fund") == []


def test_retrieve_kb_chunks_match_and_no_match(tmp_path) -> None:
    """KB similarity returns top matches and falls back when distance exceeds threshold."""
    ef = _KeywordDummyEF()
    col = get_chroma_collection(chroma_dir=tmp_path / "chroma", embedding_fn=ef)
    col.upsert(
        ids=["kb_0"],
        documents=["What is NAV?\nNAV is unit price."],
        metadatas=[{"record_type": "kb", "source_file": "basics.md", "topic": "What is NAV?"}],
    )
    hit = retrieve_kb_chunks(col, "What is NAV?", top_k=5, max_distance=0.5)
    assert hit["matched"] is True
    assert hit["best_match"]["source_file"] == "basics.md"

    miss = retrieve_kb_chunks(col, "chocolate cake recipe", top_k=5, max_distance=0.5)
    assert miss["matched"] is False
    assert miss["message"] == NO_EXPLANATION_TEXT
