from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

import src.adapters.co_spy as co_spy_module
from src.adapters import (
    AdapterError,
    AdapterRunContext,
    CoSpyAdapter,
    CoSpyResult,
    validate_evidence_artifacts,
)
from src.schemas import Case, Run, validate_evidence_context


class FakeBackend:
    model_revision = "source=fixture:weights=fixture"

    def __init__(self, expected_bytes: bytes = b"target-original") -> None:
        self.calls = 0
        self.expected_bytes = expected_bytes

    def analyze_image(self, image_bytes: bytes) -> CoSpyResult:
        self.calls += 1
        assert image_bytes == self.expected_bytes
        return CoSpyResult(
            raw_output_json=(
                b'{"branch_logits":[0.25,0.75],"logit":1.25,'
                b'"raw_sigmoid_score":0.777,"schema_version":"co_spy_progan_raw_v1"}\n'
            ),
            logit=1.25,
            raw_sigmoid_score=0.777,
            branch_logits=(0.25, 0.75),
            source_mode="RGBA",
            original_width=640,
            original_height=480,
            resized_width=341,
            resized_height=256,
            crop_left=58,
            crop_top=16,
            crop_right=282,
            crop_bottom=240,
        )

    def health_check(self) -> dict[str, object]:
        return {"status": "ready"}


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_case_and_run(tmp_path: Path) -> tuple[Case, Run]:
    image_path = tmp_path / "target.png"
    image_path.write_bytes(b"target-original")
    case = Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "case_cospy_001",
            "source_type": "fixture",
            "post": {
                "content": "CO-SPY fixture",
                "images": [
                    {
                        "image_id": "img_target",
                        "path": "target.png",
                        "role": "target",
                        "sha256": file_hash(image_path),
                    }
                ],
            },
            "comments": [],
            "metadata": {
                "platform": "synthetic",
                "product_name": None,
                "ingested_at": "2026-08-06T16:00:00+08:00",
            },
        }
    )
    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "run_cospy_001",
            "case_id": "case_cospy_001",
            "status": "analyzing",
            "runtime_profile": "local_fallback",
            "created_at": "2026-08-06T16:00:00+08:00",
            "started_at": "2026-08-06T16:00:01+08:00",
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
        "evidence_id": "EV_COSPY_001",
        "created_at": datetime.fromisoformat("2026-08-06T16:00:02+08:00"),
        "claim_ids": ("claim_01",),
    }
    values.update(changes)
    return AdapterRunContext(**values)


def test_adapter_emits_raw_artifact_and_parallel_transform_contract(
    tmp_path: Path,
) -> None:
    case, run = build_case_and_run(tmp_path)
    backend = FakeBackend()

    evidence = CoSpyAdapter(backend, "img_target").analyze(
        case, build_context(tmp_path, run)
    )[0]

    assert backend.calls == 1
    assert evidence.schema_version == "1.1"
    assert evidence.score.raw_score == 1.25
    assert evidence.score.risk_score == 0.777
    assert evidence.score.calibrated_score is None
    assert evidence.localization.mask_artifact_id is None
    assert evidence.localization.coordinate_space == "co_spy_center_crop_224x224_px"
    assert [step.operation for step in evidence.localization.transform_chain] == [
        "color_convert",
        "resize",
        "crop",
        "custom",
    ]
    resize = evidence.localization.transform_chain[1]
    assert resize.size.width == 341  # type: ignore[union-attr]
    assert resize.size.height == 256  # type: ignore[union-attr]
    crop = evidence.localization.transform_chain[2]
    assert crop.box.left == 58  # type: ignore[union-attr]
    custom = evidence.localization.transform_chain[3]
    assert custom.name == "co_spy_parallel_branch_normalize"  # type: ignore[union-attr]
    artifact = evidence.provenance.artifacts[0]
    assert artifact.kind.value == "raw_output"
    assert (
        b'"schema_version":"co_spy_progan_raw_v1"'
        in (tmp_path / artifact.path).read_bytes()
    )
    assert artifact.sha256 == file_hash(tmp_path / artifact.path)
    validate_evidence_context(case, run, [evidence])
    validate_evidence_artifacts(evidence, tmp_path)


@pytest.mark.parametrize(
    ("image_bytes", "format_label"),
    [
        (b"\xff\xd8\xff\xe0compressed", "JPEG"),
        (b"RIFF\x16\x00\x00\x00WEBPVP8 \x0a\x00\x00\x00compressed", "WebP"),
    ],
)
def test_adapter_downgrades_lossy_input_quality(
    tmp_path: Path, image_bytes: bytes, format_label: str
) -> None:
    case, run = build_case_and_run(tmp_path)
    image_path = tmp_path / "target.png"
    image_path.write_bytes(image_bytes)
    payload = case.model_dump(mode="json")
    payload["post"]["images"][0]["sha256"] = file_hash(image_path)
    lossy_case = Case.model_validate(payload)

    evidence = CoSpyAdapter(FakeBackend(image_bytes), "img_target").analyze(
        lossy_case, build_context(tmp_path, run)
    )[0]

    assert evidence.score.input_quality == "degraded"
    assert evidence.score.evidence_strength == "low"
    assert any(format_label in limitation for limitation in evidence.limitations)


def test_raw_scores_must_match_result_and_validation_precedes_publish(
    tmp_path: Path,
) -> None:
    case, run = build_case_and_run(tmp_path)
    backend = FakeBackend()
    result = backend.analyze_image(b"target-original")
    backend.analyze_image = lambda _: CoSpyResult(  # type: ignore[method-assign]
        **{
            **result.__dict__,
            "raw_output_json": result.raw_output_json.replace(
                b'"logit":1.25', b'"logit":-9.0'
            ),
        }
    )
    with pytest.raises(AdapterError, match="MODEL_OUTPUT_INVALID"):
        CoSpyAdapter(backend, "img_target").analyze(case, build_context(tmp_path, run))
    assert not (tmp_path / "artifacts").exists()


def test_evidence_validation_failure_precedes_artifact_publish(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)
    with pytest.raises(ValueError, match="claim_ids"):
        CoSpyAdapter(FakeBackend(), "img_target").analyze(
            case, build_context(tmp_path, run, claim_ids=("dup", "dup"))
        )
    assert not (tmp_path / "artifacts").exists()
    artifact = (
        tmp_path / "artifacts" / case.case_id / "EV_COSPY_001" / "raw_output.json"
    )
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"OLD-ARTIFACT")
    with pytest.raises(ValueError, match="claim_ids"):
        CoSpyAdapter(FakeBackend(), "img_target").analyze(
            case,
            build_context(
                tmp_path,
                run,
                claim_ids=("dup", "dup"),
                allow_artifact_overwrite=True,
            ),
        )
    assert artifact.read_bytes() == b"OLD-ARTIFACT"


def test_post_publish_artifact_validation_failure_restores_old_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case, run = build_case_and_run(tmp_path)
    artifact = (
        tmp_path / "artifacts" / case.case_id / "EV_COSPY_001" / "raw_output.json"
    )
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"OLD-ARTIFACT")

    def reject_artifact(*_args: object, **_kwargs: object) -> None:
        raise AdapterError("ARTIFACT_HASH_MISMATCH", "injected post-publish failure")

    monkeypatch.setattr(co_spy_module, "validate_evidence_artifacts", reject_artifact)
    with pytest.raises(AdapterError, match="ARTIFACT_HASH_MISMATCH"):
        CoSpyAdapter(FakeBackend(), "img_target").analyze(
            case,
            build_context(tmp_path, run, allow_artifact_overwrite=True),
        )

    assert artifact.read_bytes() == b"OLD-ARTIFACT"
    assert not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.bak"))


def test_hash_mismatch_stops_before_backend(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)
    backend = FakeBackend()
    (tmp_path / "target.png").write_bytes(b"tampered")

    with pytest.raises(AdapterError, match="INPUT_HASH_MISMATCH"):
        CoSpyAdapter(backend, "img_target").analyze(case, build_context(tmp_path, run))

    assert backend.calls == 0
    assert not (tmp_path / "artifacts").exists()


def test_missing_target_is_rejected(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)

    with pytest.raises(AdapterError, match="target image does not exist"):
        CoSpyAdapter(FakeBackend(), "img_missing").analyze(
            case, build_context(tmp_path, run)
        )


def test_invalid_raw_json_is_rejected_before_publish(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)

    class InvalidRawBackend(FakeBackend):
        def analyze_image(self, image_bytes: bytes) -> CoSpyResult:
            result = super().analyze_image(image_bytes)
            return CoSpyResult(
                **{**result.__dict__, "raw_output_json": b'{"truncated":'}
            )

    with pytest.raises(AdapterError, match="valid UTF-8 JSON") as error:
        CoSpyAdapter(InvalidRawBackend(), "img_target").analyze(
            case, build_context(tmp_path, run)
        )

    assert error.value.code == "ARTIFACT_WRITE_FAILED"
    assert not (tmp_path / "artifacts").exists()


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"raw_output_json": b""}, "raw_output_json"),
        ({"raw_sigmoid_score": 1.1}, "raw_sigmoid_score"),
        ({"logit": float("nan")}, "finite"),
        ({"branch_logits": (0.0,)}, "branch_logits"),
        ({"crop_right": 500}, "crop box"),
    ],
)
def test_result_rejects_invalid_values(
    changes: dict[str, object], message: str
) -> None:
    values: dict[str, object] = {
        "raw_output_json": b"{}\n",
        "logit": 0.0,
        "raw_sigmoid_score": 0.5,
        "branch_logits": (0.0, 0.0),
        "source_mode": "RGB",
        "original_width": 640,
        "original_height": 480,
        "resized_width": 341,
        "resized_height": 256,
        "crop_left": 58,
        "crop_top": 16,
        "crop_right": 282,
        "crop_bottom": 240,
    }
    values.update(changes)

    with pytest.raises(ValueError, match=message):
        CoSpyResult(**values)  # type: ignore[arg-type]


def test_clip_snapshot_rejects_extra_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    python = tmp_path / "python.exe"
    worker = tmp_path / "worker.py"
    semantic = tmp_path / "semantic.pth"
    artifact = tmp_path / "artifact.pth"
    fusion = tmp_path / "fusion.pth"
    source = tmp_path / "source"
    clip = tmp_path / "clip"
    for path in (python, worker, semantic, artifact, fusion):
        path.write_bytes(b"x")
    source.mkdir()
    clip.mkdir()
    (clip / "locked.bin").write_bytes(b"locked")
    (clip / "extra.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        co_spy_module, "CO_SPY_CLIP_FILES", {"locked.bin": (6, "locked-hash")}
    )
    hashes = {
        semantic.resolve(): co_spy_module.CO_SPY_SEMANTIC_SHA256,
        artifact.resolve(): co_spy_module.CO_SPY_ARTIFACT_SHA256,
        fusion.resolve(): co_spy_module.CO_SPY_FUSION_SHA256,
        (clip / "locked.bin").resolve(): "locked-hash",
    }
    monkeypatch.setattr(
        co_spy_module, "sha256_file", lambda path: hashes[path.resolve()]
    )
    monkeypatch.setattr(
        co_spy_module.CoSpySubprocessBackend,
        "_git_output",
        staticmethod(
            lambda _root, *args: (
                co_spy_module.CO_SPY_SOURCE_COMMIT
                if args == ("rev-parse", "HEAD")
                else ""
            )
        ),
    )
    with pytest.raises(AdapterError, match="MODEL_FILE_SET_MISMATCH"):
        co_spy_module.CoSpySubprocessBackend(
            python_executable=python,
            worker_script=worker,
            source_root=source,
            semantic_weights=semantic,
            artifact_weights=artifact,
            fusion_weights=fusion,
            clip_model_root=clip,
        )
