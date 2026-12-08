"""Phase 3: Embed chunks with FastEmbed (BAAI/bge-small-en-v1.5) and store in ChromaDB."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, List, Optional

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

DEFAULT_CHUNKS_PATH = Path("data/processed/chunks.json")
DEFAULT_CHROMA_DIR = Path("data/chroma")
COLLECTION_NAME = "navwatch"
EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"


class FastEmbedBGEFunction(EmbeddingFunction[Documents]):
    """ChromaDB-compatible local CPU ONNX embedding function using FastEmbed."""

    def __init__(self, model_name: str = EMBEDDING_MODEL_NAME) -> None:
        from fastembed import TextEmbedding

        self._model_name = model_name
        self._model = TextEmbedding(model_name=model_name)

    def __call__(self, input: Documents) -> Embeddings:
        return [vec.tolist() for vec in self._model.embed(list(input))]


def get_chroma_collection(
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    embedding_fn: Optional[EmbeddingFunction[Documents]] = None,
) -> chromadb.Collection:
    """Open or create the persistent ChromaDB collection at `chroma_dir`."""
    chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(chroma_dir))
    ef = embedding_fn or FastEmbedBGEFunction()
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=ef,
    )


def embed_and_store_chunks(
    chunks_path: Path = DEFAULT_CHUNKS_PATH,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    embedding_fn: Optional[EmbeddingFunction[Documents]] = None,
    batch_size: int = 50,
) -> int:
    """Embed every chunk in `chunks_path` and upsert into ChromaDB at `chroma_dir`."""
    chunks: List[dict[str, Any]] = json.loads(chunks_path.read_text(encoding="utf-8"))
    collection = get_chroma_collection(chroma_dir=chroma_dir, embedding_fn=embedding_fn)

    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        collection.upsert(
            ids=[item["id"] for item in batch],
            documents=[item["text"] for item in batch],
            metadatas=[item["metadata"] for item in batch],
        )

    return collection.count()


if __name__ == "__main__":
    total = embed_and_store_chunks()
    print(f"ChromaDB collection '{COLLECTION_NAME}' at '{DEFAULT_CHROMA_DIR}' now holds {total} chunks.")
