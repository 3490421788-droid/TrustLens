import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from scripts.package_kb_raw import build_package, verify_package


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_jsonl(path: Path, items: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in items) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _prepare_package_inputs(tmp_path: Path) -> tuple[Path, Path, Path]:
    repo_root = tmp_path / "repo"
    kb_root = repo_root / "data" / "kb"
    raw_path = kb_root / "raw" / "official_files" / "source.docx"
    page_path = kb_root / "raw" / "government_pages" / "source.html"
    evidence_path = repo_root / "docs" / "evidence" / "page.png"
    for path, data in (
        (raw_path, b"official-file"),
        (page_path, b"official-page"),
        (evidence_path, b"page-capture"),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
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
        "source_page_path": "raw/government_pages/source.html",
        "source_page_sha256": _sha256(page_path),
        "source_page_size_bytes": page_path.stat().st_size,
        "raw_path": "raw/official_files/source.docx",
        "raw_sha256": _sha256(raw_path),
        "raw_size_bytes": raw_path.stat().st_size,
        "source_sha256": "0" * 64,
        "document_format": "markdown",
        "local_path": "snapshots/source.md",
        "license_note": "仅测试",
        "validity_note": "仅测试",
    }
    _write_jsonl(kb_root / "source_catalog.jsonl", [catalog])
    evidence_manifest = repo_root / "docs" / "evidence" / "evidence_manifest.jsonl"
    _write_jsonl(
        evidence_manifest,
        [
            {
                "archive_path": "evidence/page.png",
                "captured_at": "2026-08-09",
                "document_id": "source-001",
                "note": "测试截图",
                "path": "docs/evidence/page.png",
                "sha256": _sha256(evidence_path),
                "size_bytes": evidence_path.stat().st_size,
                "source_url": "https://example.test/source",
            }
        ],
    )
    return repo_root, kb_root, evidence_manifest


def test_raw_package_is_deterministic_and_self_verifying(tmp_path: Path) -> None:
    repo_root, kb_root, evidence_manifest = _prepare_package_inputs(tmp_path)
    first = tmp_path / "first.zip"
    second = tmp_path / "second.zip"

    first_hash = build_package(repo_root, kb_root, evidence_manifest, first)
    second_hash = build_package(repo_root, kb_root, evidence_manifest, second)

    assert first_hash == second_hash
    assert first.read_bytes() == second.read_bytes()
    assert verify_package(first) == 3
    with zipfile.ZipFile(first) as archive:
        assert set(archive.namelist()) == {
            "README.md",
            "raw_manifest.jsonl",
            "MANIFEST_SHA256.txt",
            "official_files/source.docx",
            "government_pages/source.html",
            "evidence/page.png",
        }


def test_raw_package_rejects_changed_catalog_file(tmp_path: Path) -> None:
    repo_root, kb_root, evidence_manifest = _prepare_package_inputs(tmp_path)
    (kb_root / "raw" / "official_files" / "source.docx").write_bytes(b"tampered")

    with pytest.raises(ValueError, match="RAW_SOURCE_(SIZE|HASH)_MISMATCH"):
        build_package(repo_root, kb_root, evidence_manifest, tmp_path / "bad.zip")


def test_raw_package_rejects_changed_page_evidence(tmp_path: Path) -> None:
    repo_root, kb_root, evidence_manifest = _prepare_package_inputs(tmp_path)
    (repo_root / "docs" / "evidence" / "page.png").write_bytes(b"tampered")

    with pytest.raises(ValueError, match="PAGE_EVIDENCE_(SIZE|HASH)_MISMATCH"):
        build_package(repo_root, kb_root, evidence_manifest, tmp_path / "bad.zip")


def test_raw_package_rejects_evidence_for_unknown_source(tmp_path: Path) -> None:
    repo_root, kb_root, evidence_manifest = _prepare_package_inputs(tmp_path)
    item = json.loads(evidence_manifest.read_text(encoding="utf-8"))
    item["document_id"] = "unknown-source"
    _write_jsonl(evidence_manifest, [item])

    with pytest.raises(ValueError, match="EVIDENCE_UNKNOWN_SOURCE"):
        build_package(repo_root, kb_root, evidence_manifest, tmp_path / "bad.zip")
