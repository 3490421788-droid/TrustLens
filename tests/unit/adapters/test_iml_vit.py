from __future__ import annotations

import hashlib
import importlib
import io
import json
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

import src.adapters.iml_vit as iml_vit_module
from src.adapters import (
    AdapterError,
    AdapterRunContext,
    IMLViTAdapter,
    IMLViTResult,
    validate_evidence_artifacts,
)
from src.schemas import Case, Run, validate_evidence_context


def test_late_owner_switch_at_validation_cleanup_preserves_new_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.adapters.base as base_module

    adapter_module = importlib.import_module("src.adapters.iml_vit")
    case, run = build_case_and_run(tmp_path)
    context = build_context(tmp_path, run)
    destination = context.resolved_output_root / Path(
        context.artifact_directory(case.case_id)
    )
    original = base_module._remove_tree_safely

    def reject(*args: object) -> None:
        raise AdapterError("DATA_INTEGRITY", "injected validation failure")

    def switch_at_cleanup(path: Path, reason: str, **kwargs: object) -> None:
        if path == destination:
            claim = kwargs["claim"]
            claim.publication.claims[0].write_bytes(b"new owner")
            (destination / "new-owner.txt").write_bytes(b"preserve")
        original(path, reason, **kwargs)

    monkeypatch.setattr(adapter_module, "validate_evidence_artifacts", reject)
    monkeypatch.setattr(base_module, "_remove_tree_safely", switch_at_cleanup)
    with pytest.raises(AdapterError, match="ARTIFACT_CLAIM_LOST"):
        IMLViTAdapter(FakeBackend(), "img_after").analyze(case, context)
    assert (destination / "new-owner.txt").read_bytes() == b"preserve"
    marker = destination.with_name(f".{destination.name}.publishing.claim")
    assert marker.read_bytes() == b"new owner"


class FakeBackend:
    model_revision = "source=fixture:checkpoint=fixture"

    def __init__(self, *, width: int = 800, height: int = 600) -> None:
        self.calls = 0
        self.width = width
        self.height = height

    def analyze_image(self, image_bytes: bytes) -> IMLViTResult:
        self.calls += 1
        assert image_bytes == b"target-original"
        mask_buffer = io.BytesIO()
        Image.new("L", (1024, 1024), 204).save(mask_buffer, format="PNG")
        raw = {
            "schema_version": "iml_vit_raw_v1",
            "mask_shape": [1, 1, 1024, 1024],
            "mask_min": 0.8,
            "mask_max": 0.8,
            "mask_mean": 0.8,
            "fraction_above_threshold": 1.0,
            "threshold": 0.5,
        }
        return IMLViTResult(
            mask_png=mask_buffer.getvalue(),
            raw_output_json=(json.dumps(raw, sort_keys=True) + "\n").encode(),
            mask_min=0.8,
            mask_max=0.8,
            mask_mean=0.8,
            fraction_above_threshold=1.0,
            threshold=0.5,
            source_mode="RGBA",
            original_width=self.width,
            original_height=self.height,
        )

    def health_check(self) -> dict[str, object]:
        return {"status": "ready"}


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("fail", [False, True])
def test_adapter_borrows_joint_claim_without_committing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail: bool
) -> None:
    from src.adapters.publication import (
        claim_publication,
        finalize_publication,
        require_owned,
        rollback_publication,
    )

    case, run = build_case_and_run(tmp_path)
    context = build_context(tmp_path, run)
    directory = tmp_path / Path(context.artifact_directory(case.case_id))
    output, runtime = tmp_path / "evidence.json", tmp_path / "runtime.json"
    directory.mkdir(parents=True)
    (directory / "old.txt").write_bytes(b"old artifact")
    output.write_bytes(b"old evidence")
    runtime.write_bytes(b"old runtime")
    claim = claim_publication((output, runtime, directory), overwrite=True)
    backend = FakeBackend()
    if fail:

        def reject(*args: object) -> None:
            raise AdapterError("DATA_INTEGRITY", "injected validation failure")

        monkeypatch.setattr(iml_vit_module, "validate_evidence_artifacts", reject)
        with pytest.raises(AdapterError, match="DATA_INTEGRITY"):
            IMLViTAdapter(backend, "img_after").analyze(
                case, replace(context, publication_claim=claim)
            )
        require_owned(claim)
        rollback_publication(claim)
        assert (directory / "old.txt").read_bytes() == b"old artifact"
        assert output.read_bytes() == b"old evidence"
        assert runtime.read_bytes() == b"old runtime"
    else:
        evidence = IMLViTAdapter(backend, "img_after").analyze(
            case, replace(context, publication_claim=claim)
        )[0]
        require_owned(claim)
        assert not output.exists() and not runtime.exists()
        finalize_publication(
            claim,
            file_payloads={output: evidence.model_dump_json().encode(), runtime: b"{}"},
            required_directories=(directory,),
        )
        assert output.is_file() and runtime.read_bytes() == b"{}"
        validate_evidence_artifacts(evidence, tmp_path)
    assert backend.calls == 1
    retry = claim_publication((output, runtime, directory), overwrite=True)
    rollback_publication(retry)


@pytest.mark.parametrize("failure", [None, "model", "runtime", "validation"])
def test_formal_cli_joint_transaction_and_corrected_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str | None
) -> None:
    import scripts.run_iml_vit_adapter as cli
    import src.adapters as adapters_module
    import src.adapters.base as base_module
    import src.adapters.publication as publication_module

    case, run = build_case_and_run(tmp_path)
    context = build_context(tmp_path, run)
    case_file, run_file = tmp_path / "case.json", tmp_path / "run.json"
    case_file.write_text(case.model_dump_json(), encoding="utf-8")
    run_file.write_text(run.model_dump_json(), encoding="utf-8")
    output, runtime = tmp_path / "evidence.json", tmp_path / "runtime.json"
    destination = context.resolved_output_root / Path(
        context.artifact_directory(case.case_id)
    )
    output.write_bytes(b"old evidence")
    runtime.write_bytes(b"old runtime")
    destination.mkdir(parents=True)
    (destination / "old.txt").write_bytes(b"old artifact")
    backends: list[FakeBackend] = []
    mode = failure

    class CLIBackend(FakeBackend):
        def analyze_image(self, image_bytes: bytes) -> IMLViTResult:
            if mode == "model":
                self.calls += 1
                raise RuntimeError("injected model failure")
            return super().analyze_image(image_bytes)

        def health_check(self) -> dict[str, object]:
            if mode == "runtime":
                raise RuntimeError("injected runtime failure")
            return {"status": "ready", "contract_only": True}

    def factory(**kwargs: object) -> CLIBackend:
        backend = CLIBackend()
        backends.append(backend)
        return backend

    claims = []
    original_claim = publication_module.claim_publication
    original_finalize = publication_module.finalize_publication
    original_validate = iml_vit_module.validate_evidence_artifacts

    def acquire(*args: Any, **kwargs: Any) -> Any:
        claim = original_claim(*args, **kwargs)
        claims.append(claim)
        return claim

    def commit(claim: Any, **kwargs: Any) -> None:
        publication_module.require_owned(claim)
        assert set(claim.destinations) == {output, runtime, destination}
        assert not output.exists() and not runtime.exists()
        assert destination.is_dir()
        original_finalize(claim, **kwargs)

    def validate(evidence: Any, root: Path) -> None:
        if mode == "validation":
            raise AdapterError("DATA_INTEGRITY", "injected validation failure")
        original_validate(evidence, root)

    monkeypatch.setattr(adapters_module, "IMLViTSubprocessBackend", factory)
    monkeypatch.setattr(publication_module, "claim_publication", acquire)
    monkeypatch.setattr(base_module, "claim_publication", acquire)
    monkeypatch.setattr(publication_module, "finalize_publication", commit)
    monkeypatch.setattr(iml_vit_module, "validate_evidence_artifacts", validate)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_iml_vit_adapter.py",
            "--case",
            str(case_file),
            "--run",
            str(run_file),
            "--case-root",
            str(tmp_path),
            "--output-root",
            str(context.output_root),
            "--python-executable",
            sys.executable,
            "--source-root",
            str(tmp_path),
            "--checkpoint",
            str(case_file),
            "--target-image-id",
            "img_after",
            "--evidence-id",
            context.evidence_id,
            "--created-at",
            context.created_at.isoformat(),
            "--output",
            str(output),
            "--runtime-output",
            str(runtime),
            "--overwrite",
        ],
    )
    if failure is not None:
        with pytest.raises((RuntimeError, AdapterError), match="injected"):
            cli.main()
        assert len(claims) == 1
        assert output.read_bytes() == b"old evidence"
        assert runtime.read_bytes() == b"old runtime"
        assert (destination / "old.txt").read_bytes() == b"old artifact"
        assert all(not path.exists() for path in claims[0].claims)
        mode = None
    assert cli.main() == 0
    assert len(claims) == (2 if failure else 1)
    assert all(backend.calls == 1 for backend in backends)
    assert json.loads(runtime.read_bytes())["status"] == "ready"
    assert json.loads(output.read_bytes())["evidence_id"] == context.evidence_id
    assert not (destination / "old.txt").exists()
    assert all(not path.exists() for claim in claims for path in claim.claims)
    assert all(
        not backup.exists() for claim in claims for backup in claim.backups if backup
    )
    assert not list(destination.parent.glob(".*.tmp"))


def build_case_and_run(tmp_path: Path) -> tuple[Case, Run]:
    before_path = tmp_path / "before.png"
    after_path = tmp_path / "after.png"
    before_path.write_bytes(b"before-original")
    after_path.write_bytes(b"target-original")
    case = Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "case_iml_001",
            "source_type": "fixture",
            "post": {
                "content": "IML-ViT fixture",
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
                "ingested_at": "2026-08-06T13:00:00+08:00",
            },
        }
    )
    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "run_iml_001",
            "case_id": "case_iml_001",
            "status": "analyzing",
            "runtime_profile": "local_fallback",
            "created_at": "2026-08-06T13:00:00+08:00",
            "started_at": "2026-08-06T13:00:01+08:00",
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
        "evidence_id": "EV_IML_001",
        "created_at": datetime.fromisoformat("2026-08-06T13:00:02+08:00"),
        "claim_ids": ("claim_01",),
    }
    values.update(changes)
    return AdapterRunContext(**values)


def test_adapter_emits_mask_raw_output_and_exact_transform_chain(
    tmp_path: Path,
) -> None:
    case, run = build_case_and_run(tmp_path)
    backend = FakeBackend()

    evidence = IMLViTAdapter(backend, "img_after").analyze(
        case, build_context(tmp_path, run)
    )[0]

    assert backend.calls == 1
    assert evidence.schema_version == "1.1"
    assert evidence.localization.target_id == "img_after"
    assert evidence.localization.mask_artifact_id == "art_mask"
    assert evidence.provenance.input_sha256 == case.post.images[1].sha256
    assert evidence.score.raw_score == 0.8
    assert evidence.score.risk_score == 1.0
    assert [ref.target_id for ref in evidence.provenance.source_refs] == ["img_after"]
    assert [artifact.kind.value for artifact in evidence.provenance.artifacts] == [
        "mask",
        "raw_output",
    ]
    operations = [step.operation for step in evidence.localization.transform_chain]
    assert operations == ["color_convert", "pad", "normalize", "crop"]
    padding = evidence.localization.transform_chain[1]
    assert padding.padding.right == 224  # type: ignore[union-attr]
    assert padding.padding.bottom == 424  # type: ignore[union-attr]
    normalize = evidence.localization.transform_chain[2]
    assert normalize.mean == (0.485, 0.456, 0.406)  # type: ignore[union-attr]
    assert normalize.std == (0.229, 0.224, 0.225)  # type: ignore[union-attr]
    artifacts = {
        artifact.artifact_id: tmp_path / artifact.path
        for artifact in evidence.provenance.artifacts
    }
    with Image.open(artifacts["art_mask"]) as mask:
        assert mask.mode == "L"
        assert mask.size == (1024, 1024)
        assert mask.getextrema() == (204, 204)
    assert (
        json.loads(artifacts["art_raw_output"].read_text())["fraction_above_threshold"]
        == 1.0
    )
    for artifact in evidence.provenance.artifacts:
        assert artifact.sha256 == file_hash(tmp_path / artifact.path)
    validate_evidence_context(case, run, [evidence])
    validate_evidence_artifacts(evidence, tmp_path)


def test_adapter_omits_pad_when_input_already_covers_crop(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)

    evidence = IMLViTAdapter(FakeBackend(width=1536, height=2048), "img_after").analyze(
        case, build_context(tmp_path, run)
    )[0]

    assert [step.operation for step in evidence.localization.transform_chain] == [
        "color_convert",
        "normalize",
        "crop",
    ]


def test_hash_mismatch_stops_before_backend_and_artifacts(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)
    backend = FakeBackend()
    (tmp_path / "after.png").write_bytes(b"tampered")

    with pytest.raises(AdapterError, match="INPUT_HASH_MISMATCH"):
        IMLViTAdapter(backend, "img_after").analyze(case, build_context(tmp_path, run))

    assert backend.calls == 0
    assert not (tmp_path / "artifacts").exists()


def test_post_publish_rewrite_is_detected_and_artifacts_are_rolled_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case, run = build_case_and_run(tmp_path)
    original = iml_vit_module.write_artifact_set

    def rewrite_before_validation(**kwargs):
        callback = kwargs["post_publish_validate"]

        def tamper_then_validate() -> None:
            directory = tmp_path / kwargs["directory"]
            (directory / "mask.png").write_bytes(b"tampered")
            callback()

        kwargs["post_publish_validate"] = tamper_then_validate
        return original(**kwargs)

    monkeypatch.setattr(iml_vit_module, "write_artifact_set", rewrite_before_validation)

    with pytest.raises(AdapterError, match="DATA_INTEGRITY"):
        IMLViTAdapter(FakeBackend(), "img_after").analyze(
            case, build_context(tmp_path, run)
        )

    artifact_directory = tmp_path / "artifacts" / case.case_id / "EV_IML_001"
    assert not artifact_directory.exists()


def test_adapter_rejects_missing_target_id(tmp_path: Path) -> None:
    case, run = build_case_and_run(tmp_path)

    with pytest.raises(AdapterError, match="target image does not exist"):
        IMLViTAdapter(FakeBackend(), "img_missing").analyze(
            case, build_context(tmp_path, run)
        )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"mask_png": b""}, "mask_png"),
        ({"mask_max": 1.1}, "response range"),
        ({"threshold": 0.0}, "threshold"),
        ({"output_width": 0}, "dimensions"),
    ],
)
def test_result_rejects_invalid_backend_output(
    changes: dict[str, object], message: str
) -> None:
    values: dict[str, object] = {
        "mask_png": b"mask",
        "raw_output_json": b"{}\n",
        "mask_min": 0.0,
        "mask_max": 0.8,
        "mask_mean": 0.1,
        "fraction_above_threshold": 0.05,
        "threshold": 0.5,
        "source_mode": "RGB",
        "original_width": 800,
        "original_height": 600,
    }
    values.update(changes)

    with pytest.raises(ValueError, match=message):
        IMLViTResult(**values)  # type: ignore[arg-type]
