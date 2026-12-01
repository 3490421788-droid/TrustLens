from __future__ import annotations

import hashlib
import io
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any

import pytest
from PIL import Image
from pydantic import ValidationError

import src.adapters.base as adapter_base
import src.adapters.mediapipe_face as mediapipe_module
from src.adapters import (
    AdapterError,
    AdapterRunContext,
    MediaPipeFaceAdapter,
    MediaPipePairResult,
    validate_evidence_artifacts,
)
from src.adapters.base import write_artifact_set
from src.schemas import Case, Run, validate_evidence_context


class FakeBackend:
    model_revision = "mediapipe==fixture:locked_hash"

    def __init__(self) -> None:
        self.calls = 0

    def analyze_pair(
        self, before_bytes: bytes, after_bytes: bytes
    ) -> MediaPipePairResult:
        self.calls += 1
        assert before_bytes.startswith(b"\x89PNG")
        assert after_bytes.startswith(b"\x89PNG")
        return MediaPipePairResult(
            raw_geometry_score=0.012,
            risk_score=0.4,
            finding="fixture geometry result",
            alignment_png=b"fixture-png-bytes",
            raw_output_json=b'{"fixture":true}\n',
            alignment_matrix=(1.0, 0.0, 4.0, 0.0, 1.0, 8.0),
            output_width=640,
            output_height=480,
            evidence_strength="medium",
            input_quality="acceptable",
            relation_status="insufficient",
            limitations=("fixture limitation",),
        )

    def health_check(self) -> dict[str, object]:
        return {"status": "ready"}

    def close(self) -> None:
        return None


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def image_bytes(mode: str = "RGB", *, exif_orientation: int | None = None) -> bytes:
    color: int | tuple[int, ...]
    if mode == "L":
        color = 32
    elif mode == "RGBA":
        color = (32, 64, 96, 255)
    else:
        color = (32, 64, 96)
    image = Image.new(mode, (8, 8), color)
    buffer = io.BytesIO()
    if exif_orientation is None:
        image.save(buffer, format="PNG")
    else:
        exif = Image.Exif()
        exif[274] = exif_orientation
        image.save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def build_case_and_run(tmp_path: Path) -> tuple[Case, Run]:
    before_path = tmp_path / "before.png"
    after_path = tmp_path / "after.png"
    before_path.write_bytes(image_bytes())
    after_path.write_bytes(image_bytes())
    case = Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "case_001",
            "source_type": "fixture",
            "post": {
                "content": "before/after fixture",
                "images": [
                    {
                        "image_id": "img_before",
                        "path": "before.png",
                        "role": "before",
                        "sha256": file_hash(before_path),
                    },
                    {
                        "image_id": "img_after",
                        "path": "after.png",
                        "role": "after",
                        "sha256": file_hash(after_path),
                    },
                ],
            },
            "comments": [],
            "metadata": {
                "platform": "synthetic",
                "product_name": None,
                "ingested_at": "2026-08-06T09:00:00+08:00",
            },
        }
    )
    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "run_001",
            "case_id": "case_001",
            "status": "analyzing",
            "runtime_profile": "local_fixture",
            "created_at": "2026-08-06T09:00:00+08:00",
            "started_at": "2026-08-06T09:00:01+08:00",
            "finished_at": None,
            "duration_ms": None,
            "modules": [],
            "report_id": None,
            "failure_code": None,
        }
    )
    return case, run


def build_context(tmp_path: Path, run: Run, **changes: Any) -> AdapterRunContext:
    values: dict[str, Any] = {
        "run": run,
        "case_root": tmp_path,
        "output_root": tmp_path,
        "evidence_id": "EV_FACE_001",
        "created_at": datetime.fromisoformat("2026-08-06T09:00:02+08:00"),
        "claim_ids": ("claim_01",),
    }
    values.update(changes)
    return AdapterRunContext(**values)


def test_adapter_emits_two_hashed_source_refs_and_valid_evidence(
    tmp_path: Path,
) -> None:
    case, run = build_case_and_run(tmp_path)
    backend = FakeBackend()

    evidence = MediaPipeFaceAdapter(backend).analyze(
        case, build_context(tmp_path, run)
    )[0]

    assert backend.calls == 1
    assert evidence.localization.target_id == "img_after"
    assert evidence.provenance.input_sha256 == case.post.images[1].sha256
    assert [ref.target_id for ref in evidence.provenance.source_refs] == [
        "img_before",
        "img_after",
    ]
    assert evidence.schema_version == "1.1"
    assert evidence.localization.mask_artifact_id is None
    assert [artifact.kind.value for artifact in evidence.provenance.artifacts] == [
        "alignment",
        "raw_output",
    ]
    artifacts = {
        artifact.artifact_id: tmp_path / artifact.path
        for artifact in evidence.provenance.artifacts
    }
    assert artifacts["art_alignment"].read_bytes() == b"fixture-png-bytes"
    assert artifacts["art_raw_output"].read_bytes() == b'{"fixture":true}\n'
    for artifact in evidence.provenance.artifacts:
        assert artifact.sha256 == file_hash(tmp_path / artifact.path)
    assert [step.operation for step in evidence.localization.transform_chain] == [
        "color_convert",
        "align",
    ]
    validate_evidence_context(case, run, [evidence])
    validate_evidence_artifacts(evidence, tmp_path)


def test_hash_mismatch_stops_before_backend_and_writes_no_artifact(
    tmp_path: Path,
) -> None:
    case, run = build_case_and_run(tmp_path)
    backend = FakeBackend()
    (tmp_path / "after.png").write_bytes(b"tampered")

    with pytest.raises(AdapterError, match="INPUT_HASH_MISMATCH"):
        MediaPipeFaceAdapter(backend).analyze(case, build_context(tmp_path, run))

    assert backend.calls == 0
    assert not (tmp_path / "artifacts").exists()


@pytest.mark.parametrize(
    "roles",
    [("target", "after"), ("before", "before")],
)
def test_adapter_requires_exactly_one_before_and_after(
    tmp_path: Path, roles: tuple[str, str]
) -> None:
    case, run = build_case_and_run(tmp_path)
    payload = case.model_dump(mode="json")
    payload["post"]["images"][0]["role"] = roles[0]
    payload["post"]["images"][1]["role"] = roles[1]

    with pytest.raises(AdapterError, match="exactly one before image"):
        MediaPipeFaceAdapter(FakeBackend()).analyze(
            Case.model_validate(payload), build_context(tmp_path, run)
        )


def test_adapter_refuses_silent_artifact_overwrite(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)
    adapter = MediaPipeFaceAdapter(FakeBackend())
    context = build_context(tmp_path, run)
    adapter.analyze(case, context)

    with pytest.raises(AdapterError, match="ARTIFACT_EXISTS"):
        adapter.analyze(case, context)


def test_invalid_evidence_field_publishes_nothing_and_retry_succeeds(
    tmp_path: Path,
) -> None:
    case, run = build_case_and_run(tmp_path)

    class InvalidThenValidBackend(FakeBackend):
        def analyze_pair(
            self, before_bytes: bytes, after_bytes: bytes
        ) -> MediaPipePairResult:
            result = super().analyze_pair(before_bytes, after_bytes)
            if self.calls == 1:
                return MediaPipePairResult(
                    **{
                        **result.__dict__,
                        "evidence_strength": "not-a-contract-enum",
                    }
                )
            return result

    backend = InvalidThenValidBackend()
    adapter = MediaPipeFaceAdapter(backend)
    context = build_context(tmp_path, run)
    artifact_directory = tmp_path / context.artifact_directory(case.case_id)

    with pytest.raises(ValidationError):
        adapter.analyze(case, context)

    assert backend.calls == 1
    assert not artifact_directory.exists()

    evidence = adapter.analyze(case, context)[0]

    assert backend.calls == 2
    assert artifact_directory.is_dir()
    assert sorted(path.name for path in artifact_directory.iterdir()) == [
        "alignment.png",
        "raw_output.json",
    ]
    validate_evidence_artifacts(evidence, tmp_path)


def test_artifact_hash_verification_rejects_post_write_tampering(
    tmp_path: Path,
) -> None:
    case, run = build_case_and_run(tmp_path)
    evidence = MediaPipeFaceAdapter(FakeBackend()).analyze(
        case, build_context(tmp_path, run)
    )[0]
    artifact = tmp_path / evidence.provenance.artifacts[0].path
    artifact.write_bytes(b"tampered")

    with pytest.raises(AdapterError, match="DATA_INTEGRITY") as error:
        validate_evidence_artifacts(evidence, tmp_path)
    assert error.value.code == "DATA_INTEGRITY"


@pytest.mark.parametrize("rewrite_name", ["alignment.png", "raw_output.json"])
def test_adapter_does_not_adopt_hash_from_post_publish_rewrite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rewrite_name: str
) -> None:
    case, run = build_case_and_run(tmp_path)
    original_write_artifact_set = mediapipe_module.write_artifact_set

    def publish_then_rewrite(**kwargs: object) -> dict[str, Path]:
        paths = original_write_artifact_set(**kwargs)  # type: ignore[arg-type]
        paths[rewrite_name].write_bytes(b"post-publish-rewrite")
        return paths

    monkeypatch.setattr(mediapipe_module, "write_artifact_set", publish_then_rewrite)

    with pytest.raises(AdapterError, match="DATA_INTEGRITY") as error:
        MediaPipeFaceAdapter(FakeBackend()).analyze(case, build_context(tmp_path, run))

    assert error.value.code == "DATA_INTEGRITY"


def test_unreadable_published_artifact_uses_data_integrity_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case, run = build_case_and_run(tmp_path)
    evidence = MediaPipeFaceAdapter(FakeBackend()).analyze(
        case, build_context(tmp_path, run)
    )[0]

    def fail_published_hash(path: Path) -> str:
        raise OSError(f"fixture published read failure: {path}")

    monkeypatch.setattr(adapter_base, "sha256_file", fail_published_hash)

    with pytest.raises(AdapterError, match="DATA_INTEGRITY") as error:
        validate_evidence_artifacts(evidence, tmp_path)

    assert error.value.code == "DATA_INTEGRITY"


def test_artifact_set_write_failure_publishes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original_write_bytes = Path.write_bytes

    def fail_second_artifact(path: Path, payload: bytes) -> int:
        if path.name == "raw_output.json":
            raise OSError("fixture write failure")
        return original_write_bytes(path, payload)

    monkeypatch.setattr(Path, "write_bytes", fail_second_artifact)

    with pytest.raises(AdapterError, match="ARTIFACT_WRITE_FAILED") as error:
        write_artifact_set(
            output_root=tmp_path,
            directory=PurePosixPath("artifacts/CASE/EV"),
            payloads={
                "alignment.png": b"png",
                "raw_output.json": b"json",
            },
            overwrite=False,
        )

    assert error.value.code == "ARTIFACT_WRITE_FAILED"
    assert not (tmp_path / "artifacts" / "CASE" / "EV").exists()
    assert not list((tmp_path / "artifacts" / "CASE").glob(".EV.*.tmp"))


@pytest.mark.parametrize(
    ("corrupt_name", "corruption"),
    [
        ("alignment.png", "truncate"),
        ("raw_output.json", "truncate"),
        ("raw_output.json", "rewrite"),
    ],
)
def test_silent_artifact_corruption_is_rejected_before_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    corrupt_name: str,
    corruption: str,
) -> None:
    original_write_bytes = Path.write_bytes

    def corrupt_write(path: Path, payload: bytes) -> int:
        if path.name == corrupt_name:
            if corruption == "truncate":
                payload = payload[:-1]
            else:
                payload = bytes([payload[0] ^ 1]) + payload[1:]
        return original_write_bytes(path, payload)

    monkeypatch.setattr(Path, "write_bytes", corrupt_write)

    with pytest.raises(AdapterError, match="DATA_INTEGRITY") as error:
        write_artifact_set(
            output_root=tmp_path,
            directory=PurePosixPath("artifacts/CASE/EV"),
            payloads={
                "alignment.png": b"png-bytes",
                "raw_output.json": b'{"fixture":true}\n',
            },
            overwrite=False,
        )

    assert error.value.code == "DATA_INTEGRITY"
    assert not (tmp_path / "artifacts" / "CASE" / "EV").exists()


def test_cleanup_failure_does_not_mask_primary_write_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original_write_bytes = Path.write_bytes

    def fail_write(path: Path, payload: bytes) -> int:
        if path.name == "raw_output.json":
            raise OSError("primary write failure")
        return original_write_bytes(path, payload)

    def fail_cleanup(path: Path) -> None:
        raise OSError(f"cleanup failure: {path}")

    monkeypatch.setattr(Path, "write_bytes", fail_write)
    monkeypatch.setattr(adapter_base.shutil, "rmtree", fail_cleanup)

    with pytest.raises(AdapterError) as error:
        write_artifact_set(
            output_root=tmp_path,
            directory=PurePosixPath("artifacts/CASE/EV"),
            payloads={"alignment.png": b"png", "raw_output.json": b"json"},
            overwrite=False,
        )

    assert error.value.code == "ARTIFACT_WRITE_FAILED"
    assert "write staged artifact" in error.value.message


def test_unreadable_staged_artifact_uses_data_integrity_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original_sha256_file = adapter_base.sha256_file

    def fail_staged_hash(path: Path) -> str:
        if path.name == "raw_output.json" and path.parent.name.endswith(".tmp"):
            raise OSError("fixture staged read failure")
        return original_sha256_file(path)

    monkeypatch.setattr(adapter_base, "sha256_file", fail_staged_hash)

    with pytest.raises(AdapterError) as error:
        write_artifact_set(
            output_root=tmp_path,
            directory=PurePosixPath("artifacts/CASE/EV"),
            payloads={"alignment.png": b"png", "raw_output.json": b"json"},
            overwrite=False,
        )

    assert error.value.code == "DATA_INTEGRITY"
    assert not (tmp_path / "artifacts" / "CASE" / "EV").exists()


def test_backup_restore_failure_does_not_mask_publish_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "artifacts" / "CASE" / "EV"
    destination.mkdir(parents=True)
    (destination / "old.txt").write_bytes(b"old")
    original_replace = Path.replace

    def fail_publish_and_restore(path: Path, target: Path) -> Path:
        if path.name.endswith(".tmp") or path.name.endswith(".bak"):
            raise OSError(f"replace failure: {path.name}")
        return original_replace(path, target)

    monkeypatch.setattr(Path, "replace", fail_publish_and_restore)

    with pytest.raises(AdapterError) as error:
        write_artifact_set(
            output_root=tmp_path,
            directory=PurePosixPath("artifacts/CASE/EV"),
            payloads={"alignment.png": b"png", "raw_output.json": b"json"},
            overwrite=True,
        )

    assert error.value.code == "ARTIFACT_WRITE_FAILED"
    assert "publish complete artifact set" in error.value.message


@pytest.mark.parametrize("mode", ["L", "RGBA"])
def test_adapter_rejects_non_rgb_inputs_before_backend(
    tmp_path: Path, mode: str
) -> None:
    case, run = build_case_and_run(tmp_path)
    backend = FakeBackend()
    after_path = tmp_path / "after.png"
    if mode == "RGBA":
        image = Image.new("RGBA", (8, 8), (32, 64, 96, 255))
        image.putpixel((0, 0), (32, 64, 96, 254))
        image.save(after_path)
    else:
        after_path.write_bytes(image_bytes(mode))
    payload = case.model_dump(mode="json")
    payload["post"]["images"][1]["sha256"] = file_hash(after_path)

    with pytest.raises(AdapterError, match="must use RGB or fully opaque RGBA") as error:
        MediaPipeFaceAdapter(backend).analyze(
            Case.model_validate(payload), build_context(tmp_path, run)
        )

    assert error.value.code == "INPUT_VALIDATION_FAILED"
    assert backend.calls == 0


@pytest.mark.parametrize("rgba_indexes", [(0,), (1,), (0, 1)])
def test_adapter_accepts_opaque_rgba_and_preserves_original_hashes(
    tmp_path: Path, rgba_indexes: tuple[int, ...]
) -> None:
    case, run = build_case_and_run(tmp_path)
    payload = case.model_dump(mode="json")
    for index in rgba_indexes:
        image = payload["post"]["images"][index]
        path = tmp_path / image["path"]
        path.write_bytes(image_bytes("RGBA"))
        image["sha256"] = file_hash(path)
    case = Case.model_validate(payload)
    originals = {image.path: (tmp_path / image.path).read_bytes() for image in case.post.images}
    backend = FakeBackend()
    evidence = MediaPipeFaceAdapter(backend).analyze(case, build_context(tmp_path, run))[0]

    assert backend.calls == 1
    assert evidence.producer.preprocess_version == "mediapipe_pair_opaque_rgba_pipeline_v4"
    assert evidence.provenance.input_sha256 == case.post.images[1].sha256
    assert [ref.sha256 for ref in evidence.provenance.source_refs] == [
        image.sha256 for image in case.post.images
    ]
    chain = evidence.localization.transform_chain
    if 0 in rgba_indexes:
        assert chain[0].model_dump() == {
            "operation": "color_convert", "source_mode": "RGBA", "target_mode": "RGB"
        }
    else:
        assert chain[0].model_dump() == {
            "operation": "color_convert", "source_mode": "RGB", "target_mode": "BGR"
        }
    for path, raw in originals.items():
        assert (tmp_path / path).read_bytes() == raw
    validate_evidence_context(case, run, [evidence])


def test_adapter_rejects_exif_orientation_before_backend(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)
    backend = FakeBackend()
    after_path = tmp_path / "after.png"
    after_path.write_bytes(image_bytes(exif_orientation=6))
    payload = case.model_dump(mode="json")
    payload["post"]["images"][1]["sha256"] = file_hash(after_path)

    with pytest.raises(AdapterError, match="EXIF orientation") as error:
        MediaPipeFaceAdapter(backend).analyze(
            Case.model_validate(payload), build_context(tmp_path, run)
        )

    assert error.value.code == "INPUT_VALIDATION_FAILED"
    assert backend.calls == 0


def test_invalid_raw_json_is_rejected_before_artifact_publish(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)

    class InvalidRawBackend(FakeBackend):
        def analyze_pair(
            self, before_bytes: bytes, after_bytes: bytes
        ) -> MediaPipePairResult:
            result = super().analyze_pair(before_bytes, after_bytes)
            return MediaPipePairResult(
                **{
                    **result.__dict__,
                    "raw_output_json": b'{"truncated":',
                }
            )

    with pytest.raises(AdapterError, match="valid UTF-8 JSON") as error:
        MediaPipeFaceAdapter(InvalidRawBackend()).analyze(
            case, build_context(tmp_path, run)
        )

    assert error.value.code == "ARTIFACT_WRITE_FAILED"
    assert not (tmp_path / "artifacts").exists()


def test_raw_json_encoding_failure_has_stable_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_encoding(*args: object, **kwargs: object) -> str:
        raise ValueError("fixture encoding failure")

    monkeypatch.setattr(mediapipe_module.json, "dumps", fail_encoding)

    with pytest.raises(AdapterError, match="encode raw output JSON") as error:
        mediapipe_module._encode_raw_output({"value": 1})

    assert error.value.code == "ARTIFACT_WRITE_FAILED"


def test_png_encoding_failure_has_stable_error() -> None:
    class FailingEncoder:
        def imencode(self, extension: str, image: object) -> object:
            raise RuntimeError("fixture PNG encoding failure")

    with pytest.raises(AdapterError, match="could not encode PNG") as error:
        mediapipe_module._encode_png(  # type: ignore[arg-type]
            FailingEncoder(), object()
        )

    assert error.value.code == "ARTIFACT_WRITE_FAILED"


def test_png_buffer_conversion_failure_has_stable_error() -> None:
    class FailingBuffer:
        def tobytes(self) -> bytes:
            raise RuntimeError("fixture PNG buffer failure")

    class FailingBufferEncoder:
        def imencode(self, extension: str, image: object) -> tuple[bool, FailingBuffer]:
            return True, FailingBuffer()

    with pytest.raises(AdapterError, match="could not encode PNG") as error:
        mediapipe_module._encode_png(FailingBufferEncoder(), object())

    assert error.value.code == "ARTIFACT_WRITE_FAILED"


def test_context_rejects_unsafe_evidence_id(tmp_path: Path) -> None:
    _, run = build_case_and_run(tmp_path)

    with pytest.raises(ValueError, match="not safe"):
        build_context(tmp_path, run, evidence_id="../escape")
