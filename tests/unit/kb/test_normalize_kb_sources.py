import hashlib
import json
from pathlib import Path

import pytest

from scripts.normalize_kb_sources import verify_raw_inputs


def _write_catalog(kb_root: Path, raw_bytes: bytes) -> Path:
    raw_path = kb_root / "raw" / "official_files" / "source.doc"
    raw_path.parent.mkdir(parents=True)
    raw_path.write_bytes(raw_bytes)
    catalog = {
        "document_id": "source-001",
        "title": "测试来源",
        "source_url": "https://example.test/source",
        "publisher": "测试机构",
        "published_at": "2026-08-09",
        "retrieved_at": "2026-08-09",
        "scope": "测试",
        "source_type": "official_primary",
        "evidence_tier": "T1",
        "original_issuer": "测试机构",
        "source_page_path": None,
        "source_page_sha256": None,
        "source_page_size_bytes": None,
        "raw_path": "raw/official_files/source.doc",
        "raw_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "raw_size_bytes": len(raw_bytes),
        "source_sha256": "0" * 64,
        "document_format": "markdown",
        "local_path": "snapshots/source.md",
        "license_note": "仅测试",
        "validity_note": "仅测试",
    }
    (kb_root / "source_catalog.jsonl").write_text(
        json.dumps(catalog, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return raw_path


def test_normalization_preflight_accepts_frozen_raw(tmp_path: Path) -> None:
    kb_root = tmp_path / "kb"
    _write_catalog(kb_root, b"frozen raw")

    verify_raw_inputs(kb_root)


def test_normalization_preflight_rejects_changed_raw(tmp_path: Path) -> None:
    kb_root = tmp_path / "kb"
    raw_path = _write_catalog(kb_root, b"frozen raw")
    raw_path.write_bytes(b"changed raw")

    with pytest.raises(ValueError, match="RAW_SOURCE_(SIZE|HASH)_MISMATCH"):
        verify_raw_inputs(kb_root)
