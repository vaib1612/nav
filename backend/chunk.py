"""Phase 2: Hybrid chunking for cleaned NAV records and local knowledge base notes."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List

DEFAULT_NAV_PATH = Path("data/processed/nav_cleaned.json")
DEFAULT_KB_DIR = Path("data/kb")
DEFAULT_CHUNKS_PATH = Path("data/processed/chunks.json")


@dataclass(frozen=True)
class Chunk:
    """A single chunk ready for embedding and storage in ChromaDB."""

    id: str
    text: str
    metadata: Dict[str, str]


def chunk_nav_records(nav_records: List[dict]) -> List[Chunk]:
    """Create 1 atomic chunk per cleaned daily NAV record."""
    chunks: List[Chunk] = []
    for rec in nav_records:
        scheme_code = rec["scheme_code"]
        iso_date = rec["date"]
        display_name = rec["display_name"]
        nav_text = rec["nav_text"]
        chunks.append(
            Chunk(
                id=f"{scheme_code}_{iso_date}",
                text=f"{display_name} ({scheme_code}) NAV on {iso_date}: {nav_text}",
                metadata={
                    "record_type": "nav",
                    "fund_key": rec["fund_key"],
                    "display_name": display_name,
                    "scheme_code": scheme_code,
                    "date": iso_date,
                    "nav_text": nav_text,
                },
            )
        )
    return chunks


def chunk_markdown_sections(markdown_text: str, source_file: str) -> List[Chunk]:
    """Split a Markdown knowledge base file into section-level chunks by ## headings."""
    chunks: List[Chunk] = []
    sections = re.split(r"(?m)^##\s+", markdown_text.strip())
    idx = 0
    for section in sections:
        section = section.strip()
        if not section or section.startswith("# "):
            continue
        lines = section.splitlines()
        topic = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        if not body:
            continue
        chunks.append(
            Chunk(
                id=f"{source_file}_{idx}",
                text=f"{topic}\n{body}",
                metadata={
                    "record_type": "kb",
                    "source_file": source_file,
                    "topic": topic,
                },
            )
        )
        idx += 1
    return chunks


def build_all_chunks(
    nav_path: Path = DEFAULT_NAV_PATH,
    kb_dir: Path = DEFAULT_KB_DIR,
    output_path: Path = DEFAULT_CHUNKS_PATH,
) -> List[Chunk]:
    """Read cleaned NAVs and KB markdown files, chunk both, and save to chunks.json."""
    nav_records = json.loads(nav_path.read_text(encoding="utf-8"))
    nav_chunks = chunk_nav_records(nav_records)

    kb_chunks: List[Chunk] = []
    if kb_dir.exists():
        for md_file in sorted(kb_dir.glob("*.md")):
            kb_chunks.extend(
                chunk_markdown_sections(
                    md_file.read_text(encoding="utf-8"),
                    source_file=md_file.name,
                )
            )

    all_chunks = nav_chunks + kb_chunks
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps([asdict(c) for c in all_chunks], indent=2),
        encoding="utf-8",
    )
    return all_chunks


if __name__ == "__main__":
    chunks = build_all_chunks()
    nav_count = sum(1 for c in chunks if c.metadata["record_type"] == "nav")
    kb_count = sum(1 for c in chunks if c.metadata["record_type"] == "kb")
    print(f"Total chunks saved: {len(chunks)} (NAV: {nav_count}, KB: {kb_count})")
    print("\nSample NAV chunk:")
    print(asdict(next(c for c in chunks if c.metadata["record_type"] == "nav")))
    print("\nSample KB chunk:")
    print(asdict(next(c for c in chunks if c.metadata["record_type"] == "kb")))
