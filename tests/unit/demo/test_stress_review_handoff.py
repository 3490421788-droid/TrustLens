from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from scripts.audit_stress_review_handoff import audit_stress_handoff
from scripts.build_stress_review_handoff import (
    _expected_sources,
    _validate_payload,
    build_stress_handoff,
)


def _prepare_project(root: Path) -> None:
    for index, source in enumerate(_expected_sources(root).values()):
        source.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix == ".json":
            source.write_text(json.dumps({"index": index}), encoding="utf-8")
        else:
            source.write_text("stress evidence\n", encoding="utf-8")


def test_build_stress_handoff_has_exact_allowlist_and_hashes(tmp_path: Path) -> None:
    project_root = tmp_path / "project"
    _prepare_project(project_root)

    result = build_stress_handoff(project_root, tmp_path / "handoff")

    assert result["file_count"] == 27
    assert result["contains_model_weights"] is False
    assert result["contains_raw_case_data"] is False
    with zipfile.ZipFile(tmp_path / "handoff.zip") as archive:
        assert len(archive.namelist()) == 29
        manifest = json.loads(archive.read("manifest.json"))
        for entry in manifest["files"]:
            assert len(entry["sha256"]) == 64
            assert len(archive.read(entry["path"])) == entry["bytes"]

    audit = audit_stress_handoff(tmp_path / "handoff.zip")
    assert audit["status"] == "passed"
    assert audit["evidence_file_count"] == 27
    assert audit["zip_member_count"] == 29


def test_build_stress_handoff_rejects_missing_allowlisted_source(
    tmp_path: Path,
) -> None:
    project_root = tmp_path / "project"
    _prepare_project(project_root)
    next(iter(_expected_sources(project_root).values())).unlink()

    with pytest.raises(FileNotFoundError, match="HANDOFF_SOURCE_MISSING"):
        build_stress_handoff(project_root, tmp_path / "handoff")


@pytest.mark.parametrize(
    "member,payload,error",
    [
        ("reports/model.pth", b"weight", "MODEL_WEIGHT_FORBIDDEN"),
        (
            "reports/report.json",
            b'{"api_key":"do-not-package"}',
            "SENSITIVE_VALUE_FORBIDDEN",
        ),
    ],
)
def test_validate_payload_rejects_protected_content(
    member: str, payload: bytes, error: str
) -> None:
    with pytest.raises(ValueError, match=error):
        _validate_payload(member, payload)


def test_audit_stress_handoff_rejects_manifest_hash_mismatch(tmp_path: Path) -> None:
    project_root = tmp_path / "project"
    _prepare_project(project_root)
    build_stress_handoff(project_root, tmp_path / "handoff")
    tampered_archive = tmp_path / "tampered.zip"

    with (
        zipfile.ZipFile(tmp_path / "handoff.zip") as source,
        zipfile.ZipFile(tampered_archive, "w") as destination,
    ):
        for info in source.infolist():
            payload = source.read(info.filename)
            if info.filename == "http_runs/run_20.json":
                payload = b'{"tampered": true}'
            destination.writestr(info, payload)

    with pytest.raises(ValueError, match="MANIFEST_PAYLOAD_MISMATCH"):
        audit_stress_handoff(tampered_archive)
