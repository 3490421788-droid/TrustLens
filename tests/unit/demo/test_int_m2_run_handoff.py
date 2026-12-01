from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

import scripts.build_int_m2_run_handoff as handoff_module
from scripts.build_int_m2_run_handoff import build_handoff


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _snapshot(path: str, payload: bytes) -> dict[str, object]:
    return {
        "case_id": "case_test_001",
        "run": {"run_id": "run_test_001"},
        "evidence": [
            {
                "provenance": {
                    "artifacts": [
                        {
                            "path": path,
                            "sha256": _sha256(payload),
                            "kind": "raw_output",
                            "media_type": "application/json",
                        }
                    ]
                }
            }
        ],
    }


def test_build_handoff_verifies_and_packages_referenced_artifacts(
    tmp_path: Path,
) -> None:
    payload = b"real-artifact"
    runtime = tmp_path / "runtime"
    artifact = runtime / "artifacts/case/artifact.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(payload)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(_snapshot("artifacts/case/artifact.json", payload)),
        encoding="utf-8",
    )

    result = build_handoff(
        snapshot, runtime, tmp_path / "handoff", expected_artifact_count=1
    )

    assert result["artifact_count"] == 1
    assert result["contains_model_weights"] is False
    with zipfile.ZipFile(tmp_path / "handoff.zip") as archive:
        assert archive.read("runtime/artifacts/case/artifact.json") == payload


def test_build_handoff_rejects_hash_drift_without_output(tmp_path: Path) -> None:
    runtime = tmp_path / "runtime"
    artifact = runtime / "artifacts/case/artifact.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"tampered")
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(_snapshot("artifacts/case/artifact.json", b"expected")),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="FROZEN_ARTIFACT_SHA256_MISMATCH"):
        build_handoff(
            snapshot, runtime, tmp_path / "handoff", expected_artifact_count=1
        )

    assert not (tmp_path / "handoff").exists()
    assert not (tmp_path / "handoff.zip").exists()


def test_build_handoff_rejects_model_weight_artifact(tmp_path: Path) -> None:
    payload = b"model-weights"
    runtime = tmp_path / "runtime"
    artifact = runtime / "artifacts/model/face_landmarker.task"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(payload)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(_snapshot("artifacts/model/face_landmarker.task", payload)),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="MODEL_WEIGHT_FORBIDDEN"):
        build_handoff(
            snapshot, runtime, tmp_path / "handoff", expected_artifact_count=1
        )

    assert not (tmp_path / "handoff").exists()
    assert not (tmp_path / "handoff.zip").exists()


def test_build_handoff_rejects_source_rewrite_during_freeze(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = b"expected-artifact"
    runtime = tmp_path / "runtime"
    artifact = runtime / "artifacts/case/artifact.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(expected)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(_snapshot("artifacts/case/artifact.json", expected)),
        encoding="utf-8",
    )
    original_copy = handoff_module._copy_artifact_to_frozen

    def racing_copy(
        source: Path,
        destination: Path,
        relative_path: PurePosixPath,
        expected_sha256: str,
    ) -> dict[str, Any]:
        artifact.write_bytes(b"rewritten-after-snapshot-freeze")
        return original_copy(source, destination, relative_path, expected_sha256)

    monkeypatch.setattr(handoff_module, "_copy_artifact_to_frozen", racing_copy)

    with pytest.raises(ValueError, match="FROZEN_ARTIFACT_SHA256_MISMATCH"):
        build_handoff(
            snapshot, runtime, tmp_path / "handoff", expected_artifact_count=1
        )

    assert not (tmp_path / "handoff").exists()
    assert not (tmp_path / "handoff.zip").exists()


def test_build_handoff_rejects_frozen_rewrite_before_zip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = b"expected-artifact"
    runtime = tmp_path / "runtime"
    artifact = runtime / "artifacts/case/artifact.json"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(expected)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(
        json.dumps(_snapshot("artifacts/case/artifact.json", expected)),
        encoding="utf-8",
    )
    original_write_archive = handoff_module._write_archive

    def racing_archive(source_root: Path, archive_path: Path) -> None:
        frozen = source_root / "runtime/artifacts/case/artifact.json"
        frozen.write_bytes(b"rewritten-after-frozen-verification")
        original_write_archive(source_root, archive_path)

    monkeypatch.setattr(handoff_module, "_write_archive", racing_archive)

    with pytest.raises(ValueError, match="ZIP_ARTIFACT_SHA256_MISMATCH"):
        build_handoff(
            snapshot, runtime, tmp_path / "handoff", expected_artifact_count=1
        )

    assert not (tmp_path / "handoff").exists()
    assert not (tmp_path / "handoff.zip").exists()
