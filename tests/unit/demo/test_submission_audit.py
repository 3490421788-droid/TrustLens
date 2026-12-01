from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest
from PIL import Image

from src.demo.submission_audit import build_submission_archive_audit


def _write_archive(zip_path: Path, payloads: dict[str, bytes]) -> None:
    records = [
        {
            "path": name.removeprefix("test_dataset/"),
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
        for name, payload in sorted(payloads.items())
    ]
    manifest = "".join(json.dumps(record) + "\n" for record in records).encode()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in payloads.items():
            archive.writestr(name, payload)
        archive.writestr("test_dataset/submission_manifest.jsonl", manifest)


def _valid_payloads() -> dict[str, bytes]:
    readme = """sample_id: sample_001
source_type: self_created
source_or_generation: unit_test
license_or_permission: team_owned
ground_truth_label: manipulated
forgery_type: [\"synthetic\"]
forgery_steps: [\"unit test\"]
data_version: test_v1
comments_included: false
image_mapping:
- image_1.png <- images/source.png (role=after)
note: This directory follows the competition's suggested format.
"""
    image_buffer = io.BytesIO()
    Image.new("RGB", (2, 2), color=(128, 64, 32)).save(image_buffer, format="PNG")
    return {
        "test_dataset/sample_001/content.txt": "合成测试正文\n".encode(),
        "test_dataset/sample_001/README.txt": readme.encode(),
        "test_dataset/sample_001/image_1.png": image_buffer.getvalue(),
    }


def test_submission_archive_audit_accepts_complete_safe_package(tmp_path: Path) -> None:
    zip_path = tmp_path / "submission.zip"
    _write_archive(zip_path, _valid_payloads())

    report = build_submission_archive_audit(zip_path, expected_sample_count=1)

    assert report["status"] == "passed"
    assert report["failed_checks"] == []
    assert report["sample_count"] == 1


def test_submission_archive_audit_rejects_manifest_tampering(tmp_path: Path) -> None:
    zip_path = tmp_path / "submission.zip"
    _write_archive(zip_path, _valid_payloads())
    with (
        pytest.warns(UserWarning, match="Duplicate name"),
        zipfile.ZipFile(zip_path, "a") as archive,
    ):
        archive.writestr("test_dataset/sample_001/content.txt", b"tampered")

    report = build_submission_archive_audit(zip_path)

    assert report["status"] == "failed"
    assert "no_duplicate_entries" in report["failed_checks"]


def test_submission_archive_audit_rejects_stale_manifest_hash(tmp_path: Path) -> None:
    original_zip = tmp_path / "original.zip"
    tampered_zip = tmp_path / "tampered.zip"
    payloads = _valid_payloads()
    _write_archive(original_zip, payloads)
    with zipfile.ZipFile(original_zip) as original:
        manifest = original.read("test_dataset/submission_manifest.jsonl")
    payloads["test_dataset/sample_001/content.txt"] = b"tampered"
    with zipfile.ZipFile(tampered_zip, "w") as archive:
        for name, payload in payloads.items():
            archive.writestr(name, payload)
        archive.writestr("test_dataset/submission_manifest.jsonl", manifest)

    report = build_submission_archive_audit(tampered_zip)

    assert report["status"] == "failed"
    assert "manifest_payload_integrity" in report["failed_checks"]


def test_submission_archive_audit_rejects_unsafe_extra_entry(tmp_path: Path) -> None:
    zip_path = tmp_path / "submission.zip"
    _write_archive(zip_path, _valid_payloads())
    with zipfile.ZipFile(zip_path, "a") as archive:
        archive.writestr("../secret.txt", b"secret")

    report = build_submission_archive_audit(zip_path)

    assert report["status"] == "failed"
    assert {"safe_paths", "allowed_topology"}.issubset(report["failed_checks"])


def test_submission_archive_audit_reports_pii_shape_without_value(tmp_path: Path) -> None:
    zip_path = tmp_path / "submission.zip"
    payloads = _valid_payloads()
    sensitive_value = "13812345678"
    payloads["test_dataset/sample_001/content.txt"] = sensitive_value.encode()
    _write_archive(zip_path, payloads)

    report = build_submission_archive_audit(zip_path)

    assert report["status"] == "failed"
    assert "presentation_privacy" in report["failed_checks"]
    assert sensitive_value not in json.dumps(report, ensure_ascii=False)


def test_submission_archive_audit_rejects_pending_readme_permission(
    tmp_path: Path,
) -> None:
    zip_path = tmp_path / "submission.zip"
    payloads = _valid_payloads()
    payloads["test_dataset/sample_001/README.txt"] = payloads[
        "test_dataset/sample_001/README.txt"
    ].replace(b"team_owned", b"pending_review")
    _write_archive(zip_path, payloads)

    report = build_submission_archive_audit(zip_path)

    assert report["status"] == "failed"
    assert "sample_release_metadata" in report["failed_checks"]
    assert "pending_review" not in json.dumps(report)


def test_submission_archive_audit_rejects_undecodable_registered_image(
    tmp_path: Path,
) -> None:
    zip_path = tmp_path / "submission.zip"
    payloads = _valid_payloads()
    payloads["test_dataset/sample_001/image_1.png"] = b"not-an-image"
    _write_archive(zip_path, payloads)

    report = build_submission_archive_audit(zip_path)

    assert report["status"] == "failed"
    assert "image_decode_and_pixels" in report["failed_checks"]
