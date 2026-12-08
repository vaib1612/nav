"""Phase 3 unit tests for ChromaDB persistence and idempotent upsert (100% offline)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from backend.embed_store import embed_and_store_chunks, get_chroma_collection


class _DummyEmbeddingFn(EmbeddingFunction[Documents]):
    """Deterministic offline embedding function for unit tests."""

    def __call__(self, input: Documents) -> Embeddings:
        vectors: List[List[float]] = []
        for text in input:
            base = float(len(text) % 10 + 1)
            vectors.append([base, 1.0, 0.5, 0.25])
        return vectors


def test_embed_and_store_idempotent_and_metadata_filter(tmp_path: Path) -> None:
    """Upserting chunks twice keeps exact count and supports exact metadata filters."""
    chunks_file = tmp_path / "chunks.json"
    chunks_file.write_text(
        json.dumps([
            {
                "id": "151750_2026-11-06",
                "text": "HDFC Defence (151750) NAV on 2026-11-06: 29.68000",
                "metadata": {
                    "record_type": "nav",
                    "fund_key": "hdfc_defence",
                    "scheme_code": "151750",
                    "date": "2026-11-06",
                    "nav_text": "29.68000",
                },
            },
            {
                "id": "hdfc_funds.md_0",
                "text": "What does HDFC Defence invest in?\nDefence sector equities.",
                "metadata": {
                    "record_type": "kb",
                    "source_file": "hdfc_funds.md",
                    "topic": "What does HDFC Defence invest in?",
                },
            },
        ]),
        encoding="utf-8",
    )
    chroma_dir = tmp_path / "chroma"
    ef = _DummyEmbeddingFn()

    count_1 = embed_and_store_chunks(chunks_path=chunks_file, chroma_dir=chroma_dir, embedding_fn=ef)
    assert count_1 == 2

    # Re-running is idempotent
    count_2 = embed_and_store_chunks(chunks_path=chunks_file, chroma_dir=chroma_dir, embedding_fn=ef)
    assert count_2 == 2

    # Verify exact metadata filter lookup
    col = get_chroma_collection(chroma_dir=chroma_dir, embedding_fn=ef)
    res = col.get(where={"$and": [{"record_type": "nav"}, {"fund_key": "hdfc_defence"}]})
    assert len(res["ids"]) == 1
    assert res["metadatas"][0]["nav_text"] == "29.68000"
