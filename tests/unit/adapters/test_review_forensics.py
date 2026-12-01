from __future__ import annotations

import hashlib
import importlib
import json
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from src.adapters import AdapterError, AdapterRunContext, ReviewForensicsAdapter
from src.adapters.base import claim_artifact_set, rollback_artifact_set_claim
from src.review_forensics import ReviewForensicsAnalyzer
from src.schemas import Case, Run, validate_evidence_context


def test_late_owner_switch_at_validation_cleanup_preserves_new_owner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.adapters.base as base_module

    adapter_module = importlib.import_module("src.adapters.review_forensics")
    case, run = _build_case_and_run()
    context = _context(tmp_path, run)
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
        _adapter().analyze(case, context)
    assert (destination / "new-owner.txt").read_bytes() == b"preserve"
    marker = destination.with_name(f".{destination.name}.publishing.claim")
    assert marker.read_bytes() == b"new owner"


class FixtureEmbeddingBackend:
    revision = "bge-m3-fixture"

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray(
            [[1.0, 0.0] if index < 2 else [0.0, 1.0] for index in range(len(texts))],
            dtype=np.float32,
        )


class FixtureClusterBackend:
    revision = "hdbscan-fixture"

    def labels(self, embeddings: np.ndarray) -> tuple[int, ...]:
        return (7, 7, -1)[: len(embeddings)]


class FailingEmbeddingBackend(FixtureEmbeddingBackend):
    def encode(self, texts: list[str]) -> np.ndarray:
        raise RuntimeError("REVIEW_MODEL_UNAVAILABLE")


class MissingDependencyEmbeddingBackend(FixtureEmbeddingBackend):
    def encode(self, texts: list[str]) -> np.ndarray:
        raise ModuleNotFoundError(name="sentence_transformers")


def _build_case_and_run(*, comments: bool = True) -> tuple[Case, Run]:
    comment_rows = []
    if comments:
        comment_rows = [
            {
                "comment_id": f"comment_{index:03d}",
                "text": text,
                "timestamp": f"2026-08-09T20:{index:02d}:00+08:00",
                "rating": 5.0,
                "account_id_hash": f"sha256:{index:064x}",
            }
            for index, text in enumerate(
                ("真的很好用", "确实很好用", "包装完整"), start=1
            )
        ]
    case = Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "case_review_001",
            "source_type": "fixture",
            "post": {
                "content": "评论异常测试",
                "images": [
                    {
                        "image_id": "img_001",
                        "path": "unused.png",
                        "role": "post",
                        "sha256": "a" * 64,
                    }
                ],
            },
            "comments": comment_rows,
            "metadata": {
                "platform": "fixture",
                "product_name": None,
                "ingested_at": "2026-08-09T20:00:00+08:00",
            },
        }
    )
    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "run_review_001",
            "case_id": case.case_id,
            "status": "analyzing",
            "runtime_profile": "local_fallback",
            "created_at": "2026-08-09T20:00:00+08:00",
            "started_at": "2026-08-09T20:00:01+08:00",
            "finished_at": None,
            "duration_ms": None,
            "modules": [],
            "report_id": None,
            "failure_code": None,
        }
    )
    return case, run


def _context(tmp_path: Path, run: Run) -> AdapterRunContext:
    return AdapterRunContext(
        run=run,
        case_root=tmp_path,
        output_root=tmp_path / "output",
        evidence_id="evidence_review_001",
        created_at=datetime(2026, 8, 9, 20, 1, tzinfo=timezone.utc),
    )


def _adapter(*, failing: bool = False) -> ReviewForensicsAdapter:
    embedding = FailingEmbeddingBackend() if failing else FixtureEmbeddingBackend()
    return ReviewForensicsAdapter(
        ReviewForensicsAnalyzer(embedding, FixtureClusterBackend())
    )


def test_adapter_emits_traceable_evidence_and_transactional_artifacts(
    tmp_path: Path,
) -> None:
    case, run = _build_case_and_run()
    context = _context(tmp_path, run)

    evidence = _adapter().analyze(case, context)[0]

    validate_evidence_context(case, run, [evidence])
    assert evidence.dimension == "review_forensics"
    assert evidence.localization.comment_ids == (
        "comment_001",
        "comment_002",
        "comment_003",
    )
    assert evidence.relation.status == "insufficient"
    assert "未定位到待核查评论" in evidence.finding
    assert evidence.score.calibrated_score is None
    assert (
        evidence.provenance.input_sha256
        == hashlib.sha256(
            b"".join(
                (
                    json.dumps(
                        comment.model_dump(mode="json"),
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                        allow_nan=False,
                    )
                    + "\n"
                ).encode("utf-8")
                for comment in sorted(case.comments, key=lambda item: item.comment_id)
            )
        ).hexdigest()
    )
    assert {ref.target_id for ref in evidence.provenance.source_refs} == {
        "comment_001",
        "comment_002",
        "comment_003",
    }
    artifacts = tmp_path / "output" / "artifacts" / case.case_id / evidence.evidence_id
    assert (artifacts / "raw_output.json").is_file()
    assert (artifacts / "timeline.svg").read_bytes().startswith(b"<svg")
    assert (
        json.loads((artifacts / "raw_output.json").read_text(encoding="utf-8"))[
            "comment_count"
        ]
        == 3
    )
    assert not list((tmp_path / "output").rglob("*.publishing.claim"))
    assert not list((tmp_path / "output").rglob("*.committed"))
    assert not list((tmp_path / "output").rglob("*.tmp"))
    assert not list((tmp_path / "output").rglob("*.bak"))


def test_adapter_rejects_empty_comment_set_without_artifacts(tmp_path: Path) -> None:
    case, run = _build_case_and_run(comments=False)

    with pytest.raises(AdapterError, match="INPUT_VALIDATION_FAILED"):
        _adapter().analyze(case, _context(tmp_path, run))

    assert not (tmp_path / "output").exists()


def test_missing_behavior_topic_evidence_marks_review_scope(tmp_path: Path) -> None:
    case, run = _build_case_and_run()
    data = case.model_dump(mode="json")
    for row in data["comments"]:
        row.update(timestamp=None, account_id_hash=None, rating=None)
    case = Case.model_validate(data)
    evidence = _adapter().analyze(case, _context(tmp_path, run))[0]
    validate_evidence_context(case, run, [evidence])
    assert "未定位到待核查评论" in evidence.finding
    assert any(
        "localization_scope=review_scope_only" in item for item in evidence.limitations
    )
    assert evidence.relation.status == "insufficient"
    assert len(evidence.localization.comment_ids) == 3
    step = next(
        step
        for step in evidence.localization.transform_chain
        if getattr(step, "name", "") == "review_signal_presentation"
    )
    assert step.parameters["scope"] == "review_scope_only"
    assert not step.parameters["highlight_comment_ids"]
    assert len(step.parameters["reviewed_comment_ids"]) == 3


def test_duplicate_presentation_highlights_only_explainable_members(
    tmp_path: Path,
) -> None:
    case, run = _build_case_and_run()
    data = case.model_dump(mode="json")
    data["comments"][1]["text"] = data["comments"][0]["text"]
    case = Case.model_validate(data)
    evidence = _adapter().analyze(case, _context(tmp_path, run))[0]
    step = next(
        step
        for step in evidence.localization.transform_chain
        if getattr(step, "name", "") == "review_signal_presentation"
    )
    assert list(step.parameters["highlight_comment_ids"]) == [
        "comment_001",
        "comment_002",
    ]
    assert step.parameters["scope"] == "candidate_signals"
    assert step.parameters["coordination_assessed"] is False


def test_adapter_failure_does_not_publish_artifacts(tmp_path: Path) -> None:
    case, run = _build_case_and_run()

    with pytest.raises(AdapterError, match="REVIEW_MODEL_UNAVAILABLE"):
        _adapter(failing=True).analyze(case, _context(tmp_path, run))

    assert not (tmp_path / "output").exists()


def test_adapter_dependency_failure_has_stable_code_and_no_artifacts(
    tmp_path: Path,
) -> None:
    case, run = _build_case_and_run()
    adapter = ReviewForensicsAdapter(
        ReviewForensicsAnalyzer(
            MissingDependencyEmbeddingBackend(), FixtureClusterBackend()
        )
    )

    with pytest.raises(AdapterError) as captured:
        adapter.analyze(case, _context(tmp_path, run))

    assert captured.value.code == "REVIEW_DEPENDENCY_MISSING"
    assert not (tmp_path / "output").exists()


def test_adapter_refuses_second_publication(tmp_path: Path) -> None:
    case, run = _build_case_and_run()
    context = _context(tmp_path, run)
    adapter = _adapter()
    adapter.analyze(case, context)

    with pytest.raises(AdapterError, match="ARTIFACT_EXISTS"):
        adapter.analyze(case, context)


def test_exclusive_claim_prevents_model_execution(tmp_path: Path) -> None:
    case, run = _build_case_and_run()
    context = _context(tmp_path, run)
    claim = claim_artifact_set(
        output_root=context.resolved_output_root,
        directory=context.artifact_directory(case.case_id),
        overwrite=False,
    )
    adapter = _adapter()
    original_analyze = adapter._analyzer.analyze
    called = False

    def record_call(*args: object, **kwargs: object):
        nonlocal called
        called = True
        return original_analyze(*args, **kwargs)

    adapter._analyzer.analyze = record_call  # type: ignore[method-assign]
    try:
        with pytest.raises(AdapterError) as captured:
            adapter.analyze(case, context)
        assert captured.value.code == "ARTIFACT_CLAIM_CONFLICT"
        assert called is False
    finally:
        rollback_artifact_set_claim(claim)


def test_failed_overwrite_restores_previous_artifact_set(tmp_path: Path) -> None:
    case, run = _build_case_and_run()
    context = _context(tmp_path, run)
    evidence = _adapter().analyze(case, context)[0]
    destination = (tmp_path / "output" / evidence.provenance.artifacts[0].path).parent
    previous = {
        path.name: path.read_bytes() for path in destination.iterdir() if path.is_file()
    }

    overwrite = replace(context, allow_artifact_overwrite=True)
    with pytest.raises(AdapterError, match="REVIEW_MODEL_UNAVAILABLE"):
        _adapter(failing=True).analyze(case, overwrite)

    assert {
        path.name: path.read_bytes() for path in destination.iterdir() if path.is_file()
    } == previous
    assert not list((tmp_path / "output").rglob("*.publishing.claim"))
    assert not list((tmp_path / "output").rglob("*.committed"))
    assert not list((tmp_path / "output").rglob("*.tmp"))
    assert not list((tmp_path / "output").rglob("*.bak"))


def test_health_check_does_not_claim_inference_is_ready() -> None:
    health = _adapter().health_check()

    assert health["status"] == "configured"
    assert health["requires_inference_smoke"] is True
