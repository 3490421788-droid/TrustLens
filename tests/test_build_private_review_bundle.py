import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from scripts.build_private_review_bundle import build_bundle


def test_builds_hash_closed_zip(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "record.txt").write_text("review evidence", encoding="utf-8")
    output = tmp_path / "bundle"

    result = build_bundle(
        sources=[("records", source)],
        output_dir=output,
        bundle_name="audit_v1",
        max_part_bytes=1024 * 1024,
    )

    archive_path = output / "audit_v1.zip"
    assert result["zip_sha256"] == hashlib.sha256(archive_path.read_bytes()).hexdigest()
    with zipfile.ZipFile(archive_path) as archive:
        receipt = json.loads(archive.read("receipt.json"))
        assert archive.testzip() is None
    assert receipt["managed_file_count"] == 1
    assert receipt["files"]["payload/records/record.txt"]["sha256"] == hashlib.sha256(
        b"review evidence"
    ).hexdigest()


def test_splits_large_zip_and_preserves_whole_hash(tmp_path: Path) -> None:
    source = tmp_path / "payload.bin"
    source.write_bytes(bytes(range(256)) * 16)
    output = tmp_path / "bundle"
    result = build_bundle(
        sources=[("payload", source)],
        output_dir=output,
        bundle_name="split_v1",
        max_part_bytes=512,
    )
    rebuilt = b"".join((output / row["name"]).read_bytes() for row in result["parts"])
    assert hashlib.sha256(rebuilt).hexdigest() == result["zip_sha256"]
    assert not (output / "split_v1.zip").exists()


def test_rejects_duplicate_alias(tmp_path: Path) -> None:
    source = tmp_path / "a.txt"
    source.write_text("a", encoding="utf-8")
    with pytest.raises(ValueError, match="SOURCE_ALIAS_DUPLICATE"):
        build_bundle(
            sources=[("same", source), ("same", source)],
            output_dir=tmp_path / "bundle",
            bundle_name="invalid_v1",
            max_part_bytes=1024,
        )
