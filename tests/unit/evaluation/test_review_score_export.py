from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from src.adapters import AdapterRunContext, ReviewForensicsAdapter
from src.evaluation.review_score_export import export_review_score
from src.evaluation.review_thresholds import ReviewScoreObservation
from src.review_forensics import ReviewForensicsAnalyzer
from src.schemas import Case, Evidence, Run


class Embeddings:
    revision = "contract_fixture"

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.ones((len(texts), 2), dtype=np.float32)


class Clusters:
    revision = "contract_clusters"

    def labels(self, embeddings: np.ndarray) -> tuple[int, ...]:
        return (0, 0, -1)


def fixture(tmp_path: Path, *, missing_accounts: bool = False) -> dict[str, Any]:
    case = Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "score_case",
            "source_type": "synthetic_contract",
            "post": {
                "content": "合成合同",
                "images": [
                    {
                        "image_id": "img",
                        "path": "unused.png",
                        "role": "post",
                        "sha256": "a" * 64,
                    }
                ],
            },
            "comments": [
                {
                    "comment_id": f"c{index}",
                    "text": text,
                    "rating": 5.0,
                    "timestamp": f"2026-09-13T10:0{index}:00+08:00",
                    "account_id_hash": None
                    if missing_accounts
                    else f"sha256:{index:064x}",
                }
                for index, text in enumerate(("合成重复", "合成重复", "其他合成文字"))
            ],
            "metadata": {
                "platform": "synthetic",
                "product_name": None,
                "ingested_at": "2026-09-13T10:00:00+08:00",
            },
        }
    )
    active = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "score_run",
            "case_id": case.case_id,
            "status": "analyzing",
            "runtime_profile": "local_fallback",
            "created_at": "2026-09-13T10:00:00+08:00",
            "started_at": "2026-09-13T10:00:01+08:00",
            "finished_at": None,
            "duration_ms": None,
            "modules": [],
            "report_id": None,
            "failure_code": None,
        }
    )
    context = AdapterRunContext(
        active,
        tmp_path,
        tmp_path,
        "EV_review",
        datetime(2026, 9, 13, 3, tzinfo=timezone.utc),
    )
    item = ReviewForensicsAdapter(
        ReviewForensicsAnalyzer(Embeddings(), Clusters())
    ).analyze(case, context)[0]
    module = {
        "module_name": "review_forensics",
        "status": "completed",
        "started_at": "2026-09-13T10:00:01+08:00",
        "finished_at": "2026-09-13T10:00:02+08:00",
        "duration_ms": 1000,
        "retry_count": 0,
        "timeout_ms": 10000,
        "model_profile": "contract",
        "failure_code": None,
        "fallback_used": False,
        "is_precomputed": False,
        "output_evidence_ids": [item.evidence_id],
    }
    run = Run.model_validate(
        {
            **active.model_dump(mode="json"),
            "status": "completed",
            "finished_at": "2026-09-13T10:00:02+08:00",
            "duration_ms": 1000,
            "report_id": "report_contract",
            "modules": [module],
        }
    )
    assignment = ReviewScoreObservation.model_validate(
        {
            "schema_version": "1.0",
            "sample_id": case.case_id,
            "group_id": "source_group",
            "split": "validation",
            "source_domain": "synthetic",
            "diagnostic_label": "anomalous",
            "cohort": "other",
            "score": None,
            "model_revision": item.producer.model_revision,
            "score_version": item.score.threshold_version,
            "dataset_version": "contract_only_v1",
        }
    )
    return {
        "case": case,
        "run": run,
        "evidence": (item,),
        "assignment": assignment,
        "artifact_root": tmp_path,
    }


def test_actual_adapter_bytes_export_without_manual_score(tmp_path: Path) -> None:
    inputs = fixture(tmp_path)
    result = export_review_score(**inputs)
    assert result.observation.score == inputs["evidence"][0].score.risk_score
    assert result.abstention_reasons == ()
    assert result.version_verified is True
    assert result.raw_artifact_sha256 is not None


@pytest.mark.parametrize("kind", ["fallback", "precomputed", "fixture", "insufficient"])
def test_noneligible_output_abstains_instead_of_zero(tmp_path: Path, kind: str) -> None:
    inputs = fixture(tmp_path)
    run = inputs["run"].model_dump(mode="json")
    if kind == "fallback":
        run["modules"][0]["fallback_used"] = True
    elif kind == "precomputed":
        run["modules"][0]["is_precomputed"] = True
    elif kind == "fixture":
        run["runtime_profile"] = "local_fixture"
    else:
        item = inputs["evidence"][0].model_dump(mode="json")
        item["relation"]["status"] = "insufficient"
        inputs["evidence"] = (Evidence.model_validate(item),)
    inputs["run"] = Run.model_validate(run)
    result = export_review_score(**inputs)
    assert result.observation.score is None
    assert result.abstention_reasons


@pytest.mark.parametrize(
    "kind",
    [
        "text",
        "input_hash",
        "refs",
        "raw",
        "raw_semantics",
        "raw_partition",
        "preprocess",
        "version",
        "manual_score",
        "real_domain",
        "active",
        "orphan",
        "duplicate_owner",
    ],
)
def test_inconsistent_provenance_fails_closed(tmp_path: Path, kind: str) -> None:
    inputs = fixture(tmp_path)
    item = inputs["evidence"][0].model_dump(mode="json")
    run = inputs["run"].model_dump(mode="json")
    if kind == "text":
        case = inputs["case"].model_dump(mode="json")
        case["comments"][0]["text"] = "changed original"
        inputs["case"] = Case.model_validate(case)
    elif kind == "input_hash":
        item["provenance"]["input_sha256"] = "b" * 64
    elif kind == "refs":
        item["provenance"]["source_refs"][0]["sha256"] = "b" * 64
    elif kind in {"raw", "raw_semantics", "raw_partition"}:
        artifact = item["provenance"]["artifacts"][0]
        path = tmp_path / artifact["path"]
        raw = json.loads(path.read_bytes())
        if kind == "raw_partition":
            raw["noise_comment_ids"] = ["missing_comment"]
        else:
            raw["risk_score"] = 0.1
        payload = json.dumps(raw).encode()
        path.write_bytes(payload)
        if kind in {"raw_semantics", "raw_partition"}:
            artifact["sha256"] = hashlib.sha256(payload).hexdigest()
    elif kind == "preprocess":
        item["producer"]["preprocess_version"] = "incompatible_preprocessing"
    elif kind in {"version", "manual_score", "real_domain"}:
        field, value = {
            "version": ("model_revision", "wrong"),
            "manual_score": ("score", 0.0),
            "real_domain": ("source_domain", "real"),
        }[kind]
        inputs["assignment"] = ReviewScoreObservation.model_validate(
            {**inputs["assignment"].model_dump(mode="json"), field: value}
        )
    elif kind == "active":
        run.update(
            status="analyzing", finished_at=None, duration_ms=None, report_id=None
        )
    elif kind == "orphan":
        run["modules"] = []
    else:
        run["modules"].append({**run["modules"][0], "module_name": "other"})
    inputs["evidence"] = (Evidence.model_validate(item),)
    inputs["run"] = Run.model_validate(run)
    with pytest.raises(ValueError):
        export_review_score(**inputs)


def test_failed_module_without_evidence_is_visible_as_missing_score(
    tmp_path: Path,
) -> None:
    inputs = fixture(tmp_path)
    run = inputs["run"].model_dump(mode="json")
    run["modules"][0].update(
        status="failed", failure_code="MODEL_UNAVAILABLE", output_evidence_ids=[]
    )
    run["status"] = "partial_failed"
    inputs.update(run=Run.model_validate(run), evidence=())
    result = export_review_score(**inputs)
    assert result.observation.score is None
    assert result.version_verified is False
    assert result.abstention_reasons == ("review_module_failed",)


def test_actual_degraded_adapter_output_is_not_a_zero_score(tmp_path: Path) -> None:
    result = export_review_score(**fixture(tmp_path, missing_accounts=True))
    assert result.observation.score is None
    assert "review_input_not_acceptable" in result.abstention_reasons
    assert "low_review_evidence_strength" in result.abstention_reasons


def test_raw_replacement_after_file_validation_is_detected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import src.evaluation.review_score_export as module

    inputs = fixture(tmp_path)
    original = module.validate_evidence_artifacts

    def switch(item: Evidence, root: Path) -> None:
        original(item, root)
        (root / item.provenance.artifacts[0].path).write_bytes(
            b"changed after validation"
        )

    monkeypatch.setattr(module, "validate_evidence_artifacts", switch)
    with pytest.raises(ValueError, match="snapshot"):
        export_review_score(**inputs)


def test_cli_exports_hash_receipt_and_pipes_into_diagnostics(tmp_path: Path) -> None:
    from scripts.diagnose_review_thresholds import main as diagnose
    from scripts.export_review_scores import main

    inputs = fixture(tmp_path)
    bundle = {
        key: value.model_dump(mode="json")
        for key, value in inputs.items()
        if key in {"case", "run", "assignment"}
    }
    bundle["evidence"] = [item.model_dump(mode="json") for item in inputs["evidence"]]
    source, output, receipt = (
        tmp_path / "bundle.json",
        tmp_path / "scores.jsonl",
        tmp_path / "receipt.json",
    )
    source.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
    args = [
        "--bundle",
        str(source),
        "--artifact-root",
        str(tmp_path),
        "--output",
        str(output),
        "--receipt",
        str(receipt),
    ]
    assert main(args) == 0
    decoded = json.loads(receipt.read_bytes())
    assert (
        decoded["score_file_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    )
    assert (
        decoded["records"][0]["bundle_sha256"]
        == hashlib.sha256(source.read_bytes()).hexdigest()
    )
    assert decoded["records"][0]["version_verified"] is True
    assert (
        diagnose(
            ["--scores", str(output), "--output", str(tmp_path / "diagnostics.json")]
        )
        == 0
    )
    assert (
        json.loads((tmp_path / "diagnostics.json").read_bytes())["selection_status"]
        == "blocked"
    )
    saved = output.read_bytes(), receipt.read_bytes()
    with pytest.raises(FileExistsError):
        main(args)
    assert (output.read_bytes(), receipt.read_bytes()) == saved

    source.write_bytes(b"{}")
    with pytest.raises(ValueError):
        main(args + ["--overwrite"])
    assert (output.read_bytes(), receipt.read_bytes()) == saved


def cli_fixture(tmp_path: Path) -> tuple[list[str], Path, Path, Path, Path]:
    inputs = fixture(tmp_path)
    bundle = {
        key: value.model_dump(mode="json")
        for key, value in inputs.items()
        if key in {"case", "run", "assignment"}
    }
    bundle["evidence"] = [item.model_dump(mode="json") for item in inputs["evidence"]]
    source, output, receipt = (
        tmp_path / "bundle.json",
        tmp_path / "scores.jsonl",
        tmp_path / "receipt.json",
    )
    source.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
    raw = tmp_path / inputs["evidence"][0].provenance.artifacts[0].path
    return (
        [
            "--bundle",
            str(source),
            "--artifact-root",
            str(tmp_path),
            "--output",
            str(output),
            "--receipt",
            str(receipt),
        ],
        source,
        output,
        receipt,
        raw,
    )


def test_receipt_publish_failure_restores_both_files_and_retries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts.export_review_scores import main

    args, _source, output, receipt, _raw = cli_fixture(tmp_path)
    output.write_bytes(b"old scores")
    receipt.write_bytes(b"old receipt")
    original = Path.replace

    def fail_receipt(path: Path, target: Path) -> Path:
        if path.name.startswith(".receipt.json.") and path.suffix == ".tmp":
            assert output.read_bytes() != b"old scores"
            raise OSError("injected receipt publish failure")
        return original(path, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", fail_receipt)
        with pytest.raises(OSError, match="injected"):
            main(args + ["--overwrite"])
    assert output.read_bytes() == b"old scores"
    assert receipt.read_bytes() == b"old receipt"
    assert not list(tmp_path.glob(".*.tmp"))
    assert not list(tmp_path.glob(".*.bak"))
    assert not list(tmp_path.glob("*.publishing.claim"))
    assert main(args + ["--overwrite"]) == 0
    assert (
        json.loads(receipt.read_bytes())["score_file_sha256"]
        == hashlib.sha256(output.read_bytes()).hexdigest()
    )


@pytest.mark.parametrize("target", ["bundle", "raw", "same_output"])
def test_cli_refuses_input_or_output_aliases(tmp_path: Path, target: str) -> None:
    from scripts.export_review_scores import main

    args, source, output, _receipt, raw = cli_fixture(tmp_path)
    protected = source if target == "bundle" else raw if target == "raw" else output
    before = protected.read_bytes() if protected.exists() else None
    args[args.index("--receipt") + 1] = str(protected)
    with pytest.raises(ValueError):
        main(args + ["--overwrite"])
    assert (protected.read_bytes() if protected.exists() else None) == before
    assert not output.exists()


@pytest.mark.parametrize("status", ["failed", "timed_out", "skipped"])
def test_missing_evidence_keeps_failure_and_runtime_reasons(
    tmp_path: Path, status: str
) -> None:
    inputs = fixture(tmp_path)
    run = inputs["run"].model_dump(mode="json")
    run.update(
        status="failed", failure_code="RUN_FAILED", runtime_profile="local_fixture"
    )
    module = run["modules"][0]
    module.update(
        status=status,
        failure_code="MODULE_FAILED",
        output_evidence_ids=[],
        fallback_used=True,
        is_precomputed=True,
    )
    if status == "skipped":
        module.update(finished_at=None, duration_ms=None)
    inputs.update(run=Run.model_validate(run), evidence=())
    result = export_review_score(**inputs)
    assert result.observation.score is None
    assert set(result.abstention_reasons) == {
        f"review_module_{status}",
        "run_failed",
        "fixture_runtime",
        "review_fallback",
        "precomputed_review",
    }
