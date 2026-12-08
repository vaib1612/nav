"""Phase 2 unit tests for hybrid NAV + knowledge-base chunking (100% offline)."""

from __future__ import annotations

import json
from pathlib import Path

from backend.chunk import build_all_chunks, chunk_markdown_sections, chunk_nav_records


def test_chunk_nav_records_atomic() -> None:
    """Each NAV record produces 1 atomic chunk with deterministic ID and metadata."""
    sample = [
        {
            "fund_key": "hdfc_defence",
            "display_name": "HDFC Defence",
            "scheme_code": "151750",
            "date": "2026-11-06",
            "nav_text": "29.68000",
        }
    ]
    chunks = chunk_nav_records(sample)
    assert len(chunks) == 1
    assert chunks[0].id == "151750_2026-11-06"
    assert chunks[0].metadata["record_type"] == "nav"
    assert chunks[0].metadata["nav_text"] == "29.68000"


def test_chunk_markdown_sections() -> None:
    """Markdown sections split cleanly by ## headings with source_file metadata."""
    md = "# Title\n\n## What is NAV?\nNAV is unit price.\n\n## Volatility\nMeasures swings."
    chunks = chunk_markdown_sections(md, source_file="basics.md")
    assert len(chunks) == 2
    assert chunks[0].id == "basics.md_0"
    assert chunks[0].metadata == {
        "record_type": "kb",
        "source_file": "basics.md",
        "topic": "What is NAV?",
    }
    assert "NAV is unit price." in chunks[0].text


def test_build_all_chunks_saves_json(tmp_path: Path) -> None:
    """build_all_chunks writes combined NAV and KB chunks to output JSON."""
    nav_file = tmp_path / "nav.json"
    nav_file.write_text(
        json.dumps([
            {
                "fund_key": "hdfc_mid_cap",
                "display_name": "HDFC Mid Cap",
                "scheme_code": "118989",
                "date": "2026-12-07",
                "nav_text": "233.5310",
            }
        ]),
        encoding="utf-8",
    )
    kb_dir = tmp_path / "kb"
    kb_dir.mkdir()
    (kb_dir / "notes.md").write_text("## Topic A\nExplanation A.", encoding="utf-8")
    out_file = tmp_path / "chunks.json"

    chunks = build_all_chunks(nav_path=nav_file, kb_dir=kb_dir, output_path=out_file)
    assert len(chunks) == 2
    assert out_file.exists()
