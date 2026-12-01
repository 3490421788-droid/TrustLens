from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from src.adapters import AdapterError, AdapterRunContext, validate_evidence_artifacts
from src.adapters.ppocr import (
    OCRDetection,
    OCRResult,
    PaddleOCRBackend,
    PPOCRAdapter,
    verify_ocr_model_snapshot,
)
from src.schemas import Case, Run, validate_evidence_context


class FakeOCRBackend:
    model_revision = "paddleocr==3.7.0:PP-OCRv6:fixture"

    def __init__(self, detections: tuple[OCRDetection, ...]) -> None:
        self.detections = detections
        self.calls = 0
        self.last_shape: tuple[int, ...] | None = None

    def analyze(self, image_bgr: object) -> OCRResult:
        self.calls += 1
        self.last_shape = tuple(image_bgr.shape)  # type: ignore[attr-defined]
        return OCRResult(detections=self.detections)

    def health_check(self) -> dict[str, object]:
        return {"status": "ready"}

    def close(self) -> None:
        return None


def _write_ocr_lock(tmp_path: Path) -> tuple[Path, Path, Path]:
    detection_root = tmp_path / "det"
    recognition_root = tmp_path / "rec"
    detection_root.mkdir()
    recognition_root.mkdir()
    (detection_root / "inference.json").write_bytes(b"detection")
    (recognition_root / "inference.json").write_bytes(b"recognition")

    def record(name: str, root: Path) -> dict[str, object]:
        path = root / "inference.json"
        return {
            "name": name,
            "files": [
                {
                    "path": "inference.json",
                    "bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            ],
        }

    lock_path = tmp_path / "ocr.lock.json"
    lock_path.write_text(
        json.dumps(
            {
                "models": [
                    record("PP-OCRv6_medium_det", detection_root),
                    record("PP-OCRv6_medium_rec", recognition_root),
                ]
            }
        ),
        encoding="utf-8",
    )
    return detection_root, recognition_root, lock_path


def test_ocr_model_snapshot_verifies_complete_file_set(tmp_path: Path) -> None:
    detection_root, recognition_root, lock_path = _write_ocr_lock(tmp_path)

    revision = verify_ocr_model_snapshot(
        detection_root, recognition_root, lock_path=lock_path
    )

    assert revision.startswith("paddleocr==3.7.0:")
    assert revision.endswith(":files=2")


def test_ocr_model_snapshot_rejects_extra_file(tmp_path: Path) -> None:
    detection_root, recognition_root, lock_path = _write_ocr_lock(tmp_path)
    (detection_root / "unexpected.bin").write_bytes(b"extra")

    with pytest.raises(AdapterError, match="MODEL_FILE_SET_MISMATCH"):
        verify_ocr_model_snapshot(detection_root, recognition_root, lock_path=lock_path)


def test_ocr_model_snapshot_rejects_changed_bytes(tmp_path: Path) -> None:
    detection_root, recognition_root, lock_path = _write_ocr_lock(tmp_path)
    (recognition_root / "inference.json").write_bytes(b"tampered")

    with pytest.raises(AdapterError, match="MODEL_HASH_MISMATCH"):
        verify_ocr_model_snapshot(detection_root, recognition_root, lock_path=lock_path)


class FailingOCRBackend(FakeOCRBackend):
    def analyze(self, image_bgr: object) -> OCRResult:
        self.calls += 1
        raise RuntimeError("fixture inference failure")


def _image_bytes(
    size: tuple[int, int] = (100, 50),
    *,
    mode: str = "RGB",
    exif_orientation: int | None = None,
) -> bytes:
    color: int | tuple[int, ...]
    if mode == "L":
        color = 220
    else:
        color = (240, 240, 240)
    image = Image.new(mode, size, color)
    buffer = io.BytesIO()
    if exif_orientation is None:
        image.save(buffer, format="PNG")
    else:
        exif = Image.Exif()
        exif[274] = exif_orientation
        image.save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _build_case_and_run(
    tmp_path: Path,
    *,
    image_bytes: bytes | None = None,
) -> tuple[Case, Run]:
    image_path = tmp_path / "post.png"
    image_path.write_bytes(image_bytes or _image_bytes())
    case = Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "case_ocr_001",
            "source_type": "fixture",
            "post": {
                "content": "用户补充文字",
                "images": [
                    {
                        "image_id": "img_ocr",
                        "path": "post.png",
                        "role": "screenshot",
                        "sha256": _sha256(image_path),
                    }
                ],
            },
            "comments": [],
            "metadata": {
                "platform": "synthetic",
                "product_name": None,
                "ingested_at": "2026-08-07T20:00:00+08:00",
            },
        }
    )
    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "run_ocr_001",
            "case_id": case.case_id,
            "status": "parsing",
            "runtime_profile": "local_fallback",
            "created_at": "2026-08-07T20:00:00+08:00",
            "started_at": "2026-08-07T20:00:01+08:00",
            "finished_at": None,
            "duration_ms": None,
            "modules": [],
            "report_id": None,
            "failure_code": None,
        }
    )
    return case, run


def _context(tmp_path: Path, run: Run, **changes: Any) -> AdapterRunContext:
    values: dict[str, Any] = {
        "run": run,
        "case_root": tmp_path,
        "output_root": tmp_path,
        "evidence_id": "EV_OCR_001",
        "created_at": datetime.fromisoformat("2026-08-07T20:00:02+08:00"),
    }
    values.update(changes)
    return AdapterRunContext(**values)


def _detection(
    *,
    text: str = "7天淡纹50%",
    confidence: float = 0.96,
    quad: tuple[tuple[float, float], ...] = (
        (10.0, 10.0),
        (40.0, 10.0),
        (40.0, 20.0),
        (10.0, 20.0),
    ),
) -> OCRDetection:
    return OCRDetection(text=text, confidence=confidence, quad=quad)


def _read_raw_output(evidence: object, root: Path) -> dict[str, Any]:
    artifacts = evidence.provenance.artifacts  # type: ignore[attr-defined]
    raw = next(item for item in artifacts if item.kind.value == "raw_output")
    return json.loads((root / raw.path).read_text(encoding="utf-8"))


def test_adapter_emits_hashed_ocr_artifacts_and_valid_evidence(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path)
    backend = FakeOCRBackend((_detection(),))

    evidence = PPOCRAdapter(backend).analyze(
        case,
        _context(tmp_path, run),
        target_image_id="img_ocr",
    )[0]

    assert backend.calls == 1
    assert evidence.schema_version == "1.1"
    assert evidence.dimension == "content_parsing"
    assert evidence.localization.target_id == "img_ocr"
    assert evidence.localization.coordinate_space == "original_display_image_px"
    assert evidence.provenance.input_sha256 == case.post.images[0].sha256
    assert [item.kind.value for item in evidence.provenance.artifacts] == [
        "visualization",
        "raw_output",
    ]
    assert [step.operation for step in evidence.localization.transform_chain] == [
        "color_convert"
    ]
    raw = _read_raw_output(evidence, tmp_path)
    assert raw["lines"][0]["raw_text"] == "7天淡纹50%"
    assert raw["lines"][0]["effective_text"] == "7天淡纹50%"
    assert raw["lines"][0]["original_display_quad_px"] == [
        [10.0, 10.0],
        [40.0, 10.0],
        [40.0, 20.0],
        [10.0, 20.0],
    ]
    validate_evidence_context(case, run, [evidence])
    validate_evidence_artifacts(evidence, tmp_path)


def test_resize_coordinates_map_back_to_original_display_pixels(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path, image_bytes=_image_bytes((200, 100)))
    backend = FakeOCRBackend((_detection(),))

    evidence = PPOCRAdapter(backend, max_side_length=100).analyze(
        case,
        _context(tmp_path, run),
        target_image_id="img_ocr",
    )[0]

    assert backend.last_shape == (50, 100, 3)
    assert [step.operation for step in evidence.localization.transform_chain] == [
        "resize",
        "color_convert",
    ]
    raw = _read_raw_output(evidence, tmp_path)
    assert raw["display_size"] == {"width": 200, "height": 100}
    assert raw["processed_size"] == {"width": 100, "height": 50}
    assert raw["lines"][0]["original_display_quad_px"] == [
        [20.0, 20.0],
        [80.0, 20.0],
        [80.0, 40.0],
        [20.0, 40.0],
    ]


def test_exif_transpose_is_recorded_and_uses_display_coordinate_space(
    tmp_path: Path,
) -> None:
    case, run = _build_case_and_run(
        tmp_path,
        image_bytes=_image_bytes((80, 40), exif_orientation=6),
    )
    backend = FakeOCRBackend((_detection(quad=((5, 5), (20, 5), (20, 10), (5, 10))),))

    evidence = PPOCRAdapter(backend).analyze(
        case,
        _context(tmp_path, run),
        target_image_id="img_ocr",
    )[0]

    assert backend.last_shape == (80, 40, 3)
    assert [step.operation for step in evidence.localization.transform_chain] == [
        "exif_transpose",
        "color_convert",
    ]
    assert evidence.localization.transform_chain[0].orientation == 6  # type: ignore[union-attr]
    raw = _read_raw_output(evidence, tmp_path)
    assert raw["stored_size"] == {"width": 80, "height": 40}
    assert raw["display_size"] == {"width": 40, "height": 80}


def test_non_rgb_input_conversion_is_recorded(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path, image_bytes=_image_bytes(mode="L"))
    backend = FakeOCRBackend((_detection(),))

    evidence = PPOCRAdapter(backend).analyze(
        case,
        _context(tmp_path, run),
        target_image_id="img_ocr",
    )[0]

    assert backend.last_shape == (50, 100, 3)
    assert [step.operation for step in evidence.localization.transform_chain] == [
        "color_convert",
        "color_convert",
    ]
    first_step = evidence.localization.transform_chain[0]
    assert first_step.source_mode == "L"  # type: ignore[union-attr]
    assert first_step.target_mode == "RGB"  # type: ignore[union-attr]


def test_low_confidence_without_correction_remains_insufficient(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path)
    backend = FakeOCRBackend((_detection(text="SPFSO+", confidence=0.42),))

    evidence = PPOCRAdapter(backend, confidence_threshold=0.8).analyze(
        case,
        _context(tmp_path, run),
        target_image_id="img_ocr",
    )[0]

    assert evidence.relation.status.value == "insufficient"
    assert evidence.score.input_quality.value == "degraded"
    raw = _read_raw_output(evidence, tmp_path)
    assert raw["requires_human_review"] is True
    assert raw["lines"][0]["correction_status"] == "pending"
    assert "低置信度" in evidence.finding


def test_low_confidence_correction_preserves_raw_and_effective_text(
    tmp_path: Path,
) -> None:
    case, run = _build_case_and_run(tmp_path)
    backend = FakeOCRBackend((_detection(text="SPFSO+", confidence=0.42),))

    evidence = PPOCRAdapter(backend, confidence_threshold=0.8).analyze(
        case,
        _context(tmp_path, run),
        target_image_id="img_ocr",
        corrections={"ocr_001": "SPF50+"},
    )[0]

    raw = _read_raw_output(evidence, tmp_path)
    assert raw["requires_human_review"] is False
    assert raw["lines"][0]["raw_text"] == "SPFSO+"
    assert raw["lines"][0]["corrected_text"] == "SPF50+"
    assert raw["lines"][0]["effective_text"] == "SPF50+"
    assert raw["lines"][0]["correction_status"] == "corrected"


def test_high_confidence_text_cannot_be_overwritten(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path)

    with pytest.raises(AdapterError, match="OCR_CORRECTION_INVALID"):
        PPOCRAdapter(FakeOCRBackend((_detection(confidence=0.99),))).analyze(
            case,
            _context(tmp_path, run),
            target_image_id="img_ocr",
            corrections={"ocr_001": "替换文本"},
        )

    assert not (tmp_path / "artifacts").exists()


@pytest.mark.parametrize(
    "corrections",
    [
        {"missing": "SPF50+"},
        {"ocr_001": "   "},
    ],
)
def test_invalid_correction_writes_no_artifacts(
    tmp_path: Path,
    corrections: dict[str, str],
) -> None:
    case, run = _build_case_and_run(tmp_path)
    backend = FakeOCRBackend((_detection(confidence=0.4),))

    with pytest.raises(AdapterError, match="OCR_CORRECTION_INVALID"):
        PPOCRAdapter(backend).analyze(
            case,
            _context(tmp_path, run),
            target_image_id="img_ocr",
            corrections=corrections,
        )

    assert not (tmp_path / "artifacts").exists()


def test_hash_mismatch_stops_before_backend_and_artifacts(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path)
    backend = FakeOCRBackend((_detection(),))
    (tmp_path / "post.png").write_bytes(b"tampered")

    with pytest.raises(AdapterError, match="INPUT_HASH_MISMATCH"):
        PPOCRAdapter(backend).analyze(
            case,
            _context(tmp_path, run),
            target_image_id="img_ocr",
        )

    assert backend.calls == 0
    assert not (tmp_path / "artifacts").exists()


def test_missing_target_is_rejected_before_backend(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path)
    backend = FakeOCRBackend((_detection(),))

    with pytest.raises(AdapterError, match="TARGET_NOT_FOUND"):
        PPOCRAdapter(backend).analyze(
            case,
            _context(tmp_path, run),
            target_image_id="missing",
        )

    assert backend.calls == 0


def test_backend_coordinates_outside_processed_image_publish_nothing(
    tmp_path: Path,
) -> None:
    case, run = _build_case_and_run(tmp_path)
    backend = FakeOCRBackend(
        (_detection(quad=((10, 10), (101, 10), (101, 20), (10, 20))),)
    )

    with pytest.raises(AdapterError, match="OCR_OUTPUT_INVALID"):
        PPOCRAdapter(backend).analyze(
            case,
            _context(tmp_path, run),
            target_image_id="img_ocr",
        )

    assert not (tmp_path / "artifacts").exists()


def test_backend_exception_is_mapped_and_publishes_nothing(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path)
    backend = FailingOCRBackend(())

    with pytest.raises(AdapterError, match="OCR_INFERENCE_FAILED"):
        PPOCRAdapter(backend).analyze(
            case,
            _context(tmp_path, run),
            target_image_id="img_ocr",
        )

    assert backend.calls == 1
    assert not (tmp_path / "artifacts").exists()


def test_existing_artifact_set_is_not_overwritten_by_default(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path)
    adapter = PPOCRAdapter(FakeOCRBackend((_detection(),)))
    context = _context(tmp_path, run)
    first = adapter.analyze(case, context, target_image_id="img_ocr")[0]
    raw_artifact = next(
        item for item in first.provenance.artifacts if item.kind.value == "raw_output"
    )
    original_bytes = (tmp_path / raw_artifact.path).read_bytes()

    with pytest.raises(AdapterError, match="ARTIFACT_EXISTS"):
        adapter.analyze(case, context, target_image_id="img_ocr")

    assert (tmp_path / raw_artifact.path).read_bytes() == original_bytes


@pytest.mark.parametrize("failure_mode", ["hash_mismatch", "unreadable"])
def test_post_publish_validation_failure_rolls_back_and_allows_retry(
    failure_mode: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.adapters.ppocr as ppocr_module

    case, run = _build_case_and_run(tmp_path)
    original_validate = ppocr_module.validate_evidence_artifacts

    def fail_validation(evidence: object, output_root: Path) -> None:
        if failure_mode == "hash_mismatch":
            artifact = evidence.provenance.artifacts[0]  # type: ignore[attr-defined]
            (output_root / artifact.path).write_bytes(b"tampered after publication")
            original_validate(evidence, output_root)
            return
        raise AdapterError(
            "DATA_INTEGRITY",
            "artifact cannot be read for SHA-256 verification",
        )

    monkeypatch.setattr(ppocr_module, "validate_evidence_artifacts", fail_validation)

    adapter = PPOCRAdapter(FakeOCRBackend((_detection(),)))
    context = _context(tmp_path, run)
    with pytest.raises(AdapterError, match="DATA_INTEGRITY") as error:
        adapter.analyze(case, context, target_image_id="img_ocr")

    assert error.value.code == "DATA_INTEGRITY"
    artifact_directory = tmp_path / "artifacts" / case.case_id / context.evidence_id
    assert not artifact_directory.exists()

    monkeypatch.setattr(ppocr_module, "validate_evidence_artifacts", original_validate)
    evidence = adapter.analyze(case, context, target_image_id="img_ocr")[0]
    validate_evidence_artifacts(evidence, tmp_path)


def test_post_publish_validation_failure_restores_overwritten_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.adapters.ppocr as ppocr_module

    case, run = _build_case_and_run(tmp_path)
    adapter = PPOCRAdapter(FakeOCRBackend((_detection(),)))
    context = _context(tmp_path, run, allow_artifact_overwrite=True)
    first = adapter.analyze(case, context, target_image_id="img_ocr")[0]
    artifact_directory = tmp_path / "artifacts" / case.case_id / context.evidence_id
    sentinel = artifact_directory / "existing-only.txt"
    sentinel.write_bytes(b"preserve the complete previous artifact set")
    previous_files = {
        path.name: path.read_bytes() for path in artifact_directory.iterdir()
    }
    original_validate = ppocr_module.validate_evidence_artifacts

    def tamper_then_validate(evidence: object, output_root: Path) -> None:
        artifact = evidence.provenance.artifacts[0]  # type: ignore[attr-defined]
        (output_root / artifact.path).write_bytes(b"tampered after publication")
        original_validate(evidence, output_root)

    monkeypatch.setattr(
        ppocr_module, "validate_evidence_artifacts", tamper_then_validate
    )

    with pytest.raises(AdapterError, match="DATA_INTEGRITY") as error:
        adapter.analyze(case, context, target_image_id="img_ocr")

    assert error.value.code == "DATA_INTEGRITY"
    assert {
        path.name: path.read_bytes() for path in artifact_directory.iterdir()
    } == previous_files

    monkeypatch.setattr(ppocr_module, "validate_evidence_artifacts", original_validate)
    retried = adapter.analyze(case, context, target_image_id="img_ocr")[0]
    assert not sentinel.exists()
    validate_evidence_artifacts(retried, tmp_path)
    validate_evidence_artifacts(first, tmp_path)


def test_post_publish_cleanup_failure_keeps_primary_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import src.adapters.base as adapter_base
    import src.adapters.ppocr as ppocr_module

    case, run = _build_case_and_run(tmp_path)

    def reject_published_artifacts(evidence: object, output_root: Path) -> None:
        raise AdapterError("DATA_INTEGRITY", "fixture post-publish failure")

    def fail_cleanup(path: Path) -> None:
        raise OSError(f"fixture cleanup failure: {path}")

    monkeypatch.setattr(
        ppocr_module, "validate_evidence_artifacts", reject_published_artifacts
    )
    monkeypatch.setattr(adapter_base.shutil, "rmtree", fail_cleanup)

    with pytest.raises(AdapterError, match="DATA_INTEGRITY") as error:
        PPOCRAdapter(FakeOCRBackend((_detection(),))).analyze(
            case,
            _context(tmp_path, run),
            target_image_id="img_ocr",
        )

    assert error.value.code == "DATA_INTEGRITY"
    assert "published artifact rollback after validation failed" in caplog.text


def test_paddle_backend_rejects_mismatched_result_arrays() -> None:
    class FakePipeline:
        def predict(self, *args: object, **kwargs: object) -> list[dict[str, object]]:
            return [
                {
                    "rec_texts": ["7 DAY"],
                    "rec_scores": [0.99, 0.98],
                    "rec_polys": [[(0, 0), (1, 0), (1, 1), (0, 1)]],
                }
            ]

    backend = PaddleOCRBackend.__new__(PaddleOCRBackend)
    backend._pipeline = FakePipeline()  # type: ignore[attr-defined]

    with pytest.raises(AdapterError, match="OCR_OUTPUT_INVALID"):
        backend.analyze(object())


@pytest.mark.parametrize(
    ("keyword", "value"),
    [
        ("confidence_threshold", 0.0),
        ("confidence_threshold", True),
        ("max_side_length", 31),
        ("max_side_length", 128.5),
        ("max_side_length", True),
    ],
)
def test_invalid_adapter_configuration_is_rejected(keyword: str, value: object) -> None:
    with pytest.raises(ValueError):
        PPOCRAdapter(FakeOCRBackend(()), **{keyword: value})  # type: ignore[arg-type]


def test_empty_ocr_result_is_a_valid_insufficient_evidence(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path)

    evidence = PPOCRAdapter(FakeOCRBackend(())).analyze(
        case,
        _context(tmp_path, run),
        target_image_id="img_ocr",
    )[0]

    assert evidence.relation.status.value == "insufficient"
    assert evidence.score.raw_score == 0.0
    raw = _read_raw_output(evidence, tmp_path)
    assert raw["lines"] == []
    assert raw["requires_human_review"] is True


@pytest.mark.parametrize("texts", [["", "   "], ["", "visible", "\t"]])
def test_paddle_blank_lines_are_omitted_and_recorded(tmp_path: Path, texts) -> None:
    class Pipeline:
        def predict(self, *args, **kwargs):
            return [
                {
                    "rec_texts": texts,
                    "rec_scores": [0.9] * len(texts),
                    "rec_polys": [[(0, 0), (10, 0), (10, 10), (0, 10)]] * len(texts),
                }
            ]

    backend = PaddleOCRBackend.__new__(PaddleOCRBackend)
    backend._pipeline = Pipeline()
    backend.model_revision = "synthetic-pipeline-no-model"
    result = backend.analyze(None)
    assert result.discarded_blank_lines == 2
    assert [d.text for d in result.detections] == (
        ["visible"] if "visible" in texts else []
    )
    case, run = _build_case_and_run(tmp_path)
    evidence = PPOCRAdapter(backend).analyze(
        case, _context(tmp_path, run), target_image_id="img_ocr"
    )[0]
    raw = _read_raw_output(evidence, tmp_path)
    assert raw["discarded_blank_lines"] == 2
    assert len(raw["lines"]) == len(result.detections)
    if not result.detections:
        assert evidence.relation.status.value == "insufficient"
    assert any("空文本行" in text for text in evidence.limitations)


@pytest.mark.parametrize(
    "text,score,polygon",
    [
        (None, 0.9, [(0, 0)] * 4),
        ("visible", float("nan"), [(0, 0)] * 4),
        ("visible", 0.9, [(0, 0)]),
    ],
)
def test_paddle_nonblank_malformed_lines_remain_errors(text, score, polygon) -> None:
    class Pipeline:
        def predict(self, *args, **kwargs):
            return [
                {"rec_texts": [text], "rec_scores": [score], "rec_polys": [polygon]}
            ]

    backend = PaddleOCRBackend.__new__(PaddleOCRBackend)
    backend._pipeline = Pipeline()
    with pytest.raises(AdapterError, match="OCR_OUTPUT_INVALID"):
        backend.analyze(None)


def test_run_case_mismatch_writes_no_artifacts(tmp_path: Path) -> None:
    case, run = _build_case_and_run(tmp_path)
    payload = run.model_dump(mode="json")
    payload["case_id"] = "another_case"

    with pytest.raises(AdapterError, match="INPUT_VALIDATION_FAILED"):
        PPOCRAdapter(FakeOCRBackend((_detection(),))).analyze(
            case,
            _context(tmp_path, Run.model_validate(payload)),
            target_image_id="img_ocr",
        )

    assert not (tmp_path / "artifacts").exists()
