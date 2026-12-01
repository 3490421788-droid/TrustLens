import json
import shutil
from pathlib import Path

import pytest

from src.kb.builder import build_snapshot, sha256_file
from src.kb.contracts import KBChunk

KB_ROOT = Path(__file__).parents[3] / "data" / "kb"


def test_frozen_catalog_builds_ten_sources_and_citable_chunks() -> None:
    sources, chunks = build_snapshot(KB_ROOT, chunk_chars=120, write_outputs=False)
    assert len(sources) == 10
    assert chunks
    assert {source.evidence_tier for source in sources} == {"T1", "T2"}
    assert all(source.raw_sha256 != source.source_sha256 for source in sources)
    assert all(source.raw_size_bytes > 0 for source in sources)
    source_ids = {source.document_id for source in sources}
    assert {chunk.document_id for chunk in chunks} == source_ids
    for chunk in chunks:
        assert chunk.char_end > chunk.char_start
        assert chunk.source_sha256 == next(
            source.source_sha256
            for source in sources
            if source.document_id == chunk.document_id
        )


def test_catalog_hash_is_reproducible() -> None:
    catalog = [
        json.loads(line)
        for line in (KB_ROOT / "source_catalog.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    for item in catalog:
        assert item["source_sha256"] == sha256_file(KB_ROOT / item["local_path"])


def test_generated_indexes_use_lf_bytes(tmp_path: Path) -> None:
    temporary_root = tmp_path / "kb"
    temporary_root.mkdir()
    shutil.copy2(KB_ROOT / "source_catalog.jsonl", temporary_root)
    shutil.copytree(KB_ROOT / "snapshots", temporary_root / "snapshots")

    build_snapshot(temporary_root)

    assert b"\r\n" not in (temporary_root / "sources.jsonl").read_bytes()
    assert b"\r\n" not in (temporary_root / "chunks.jsonl").read_bytes()


def test_chunk_rejects_invalid_span() -> None:
    with pytest.raises(ValueError):
        KBChunk(
            document_id="doc",
            chunk_id="doc-chunk-001",
            text="x",
            section="snapshot",
            char_start=2,
            char_end=2,
            source_sha256="0" * 64,
        )
