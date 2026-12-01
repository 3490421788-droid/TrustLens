"""Training runner contract tests; no model is loaded or trained."""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

import scripts.run_claim_type_training as runner
from scripts.run_claim_type_training import (
    RunContractError,
    _probe_repository,
    execute,
    validate_config,
)
from scripts.validate_claim_training_model_snapshot import (
    EXPECTED_METADATA,
    FROZEN_LOCK_SHA256,
)

MODEL_WEIGHT_SHA256 = "db0506d985574b80c33eec1cf13bd4c130585568753175871095ca13dbad9e23"


def write_fixture(tmp_path: Path, run_id: str, fail_after: int | None) -> Path:
    data = b'{"sample_id":"one","text":"fixture"}\n'
    model = b"not-a-model-contract-fixture\n"
    data_path = tmp_path / "private-data.jsonl"
    model_path = tmp_path / "model.fixture"
    data_path.write_bytes(data)
    model_path.write_bytes(model)
    config = {
        "schema_version": "claim_type_training_runner_v1",
        "run_id": run_id,
        "task_id": "B-TRAIN-60",
        "owner": "member_b",
        "purpose": "training_contract_smoke",
        "code": {"git_commit": "1" * 40, "dirty_worktree": False},
        "data": {
            "path": str(data_path),
            "sha256": hashlib.sha256(data).hexdigest(),
            "sample_count": 1,
            "dataset_role": "development_pipeline_smoke",
        },
        "model": {
            "name": EXPECTED_METADATA["name"],
            "revision": EXPECTED_METADATA["model_revision"],
            "asset_path": str(model_path),
            "asset_sha256": MODEL_WEIGHT_SHA256,
            "model_lock_path": str(
                Path(__file__).resolve().parents[1]
                / "models/member-b-claim-training-model.candidate.lock.json"
            ),
            "model_lock_sha256": FROZEN_LOCK_SHA256,
            "license_review_sha": EXPECTED_METADATA["license_review_sha"],
        },
        "training": {"enabled": False, "epochs": 3, "checkpoint_interval": 1},
        "backend": {"kind": "contract_probe", "fail_after_epoch": fail_after},
        "authorization": {
            "execution_status": "CONTRACT_TEST_ONLY",
            "review_sha": None,
            "formal_metrics_enabled": False,
        },
    }
    path = tmp_path / f"{run_id}.json"
    path.write_bytes(
        (
            json.dumps(config, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode()
    )
    return path


def execute_fixture(
    config: Path, output_root: Path, resume_from: Path | None = None
) -> Path:
    return execute(
        config,
        output_root,
        resume_from,
        repo_root=config.parent,
        repository_probe=lambda _root: ("1" * 40, False),
        model_reader=lambda model: Path(model["asset_path"]).read_bytes(),
    )


def manifest(run: Path) -> dict[str, object]:
    return json.loads((run / "run_manifest.json").read_text("utf-8"))


def test_success_is_atomic_and_explicitly_non_training(tmp_path: Path) -> None:
    config = write_fixture(tmp_path, "20260915-1200-member_b-B-TRAIN-60-contract", None)
    run = execute_fixture(config, tmp_path / "runs")
    result = manifest(run)
    assert result["status"] == "succeeded"
    assert result["model_training_performed"] is False
    assert result["formal_metrics"] is False
    assert (run / "SUCCESS.json").is_file()
    assert not (run / "FAILURE.json").exists()
    assert not list((tmp_path / "runs").glob("*.staging"))
    assert "contract probe epoch=3\n" in (run / "stdout.log").read_text("utf-8")
    assert b"\r" not in (run / "stdout.log").read_bytes()


def test_failure_is_published_with_checkpoint_and_can_resume(tmp_path: Path) -> None:
    failed_config = write_fixture(
        tmp_path, "20260915-1201-member_b-B-TRAIN-60-contract", 1
    )
    failed = execute_fixture(failed_config, tmp_path / "runs")
    failure = json.loads((failed / "FAILURE.json").read_text("utf-8"))
    assert manifest(failed)["status"] == "failed"
    assert failure["recoverable"] is True
    assert failure["last_checkpoint"] == "checkpoints/epoch-0001.json"
    assert not (failed / "SUCCESS.json").exists()

    resumed_config = write_fixture(
        tmp_path, "20260915-1202-member_b-B-TRAIN-60-contract", None
    )
    resumed = execute_fixture(resumed_config, tmp_path / "runs", failed)
    result = manifest(resumed)
    assert result["status"] == "succeeded"
    assert result["parent_run"] == failed.name
    assert "epoch=1" not in (resumed / "stdout.log").read_text("utf-8")
    assert "epoch=2" in (resumed / "stdout.log").read_text("utf-8")


def test_existing_output_and_changed_resume_contract_fail_closed(
    tmp_path: Path,
) -> None:
    config = write_fixture(tmp_path, "20260915-1203-member_b-B-TRAIN-60-contract", None)
    execute_fixture(config, tmp_path / "runs")
    with pytest.raises(RunContractError, match="OUTPUT_ALREADY_EXISTS"):
        execute_fixture(config, tmp_path / "runs")

    failed_config = write_fixture(
        tmp_path, "20260915-1204-member_b-B-TRAIN-60-contract", 1
    )
    failed = execute_fixture(failed_config, tmp_path / "runs")
    changed = write_fixture(
        tmp_path, "20260915-1205-member_b-B-TRAIN-60-contract", None
    )
    payload = json.loads(changed.read_text("utf-8"))
    payload["training"]["epochs"] = 4
    changed.write_bytes((json.dumps(payload, indent=2, sort_keys=True) + "\n").encode())
    with pytest.raises(RunContractError, match="RESUME_CONTRACT_MISMATCH"):
        execute_fixture(changed, tmp_path / "other-runs", failed)


def test_resume_rejects_receipt_expansion_and_any_artifact_tamper(
    tmp_path: Path,
) -> None:
    failed_config = write_fixture(
        tmp_path, "20260915-1209-member_b-B-TRAIN-60-contract", 1
    )
    failed = execute_fixture(failed_config, tmp_path / "runs")
    failure_path = failed / "FAILURE.json"
    failure = json.loads(failure_path.read_text("utf-8"))
    failure["training_authorized"] = True
    failure_path.write_text(json.dumps(failure) + "\n", encoding="utf-8", newline="\n")
    resumed_config = write_fixture(
        tmp_path, "20260915-1210-member_b-B-TRAIN-60-contract", None
    )
    with pytest.raises(RunContractError, match="RESUME_FAILURE_FIELDS_MISMATCH"):
        execute_fixture(resumed_config, tmp_path / "other-runs", failed)

    failed = execute_fixture(
        write_fixture(tmp_path, "20260915-1211-member_b-B-TRAIN-60-contract", 1),
        tmp_path / "runs",
    )
    (failed / "stdout.log").write_text("tampered\n", encoding="utf-8", newline="\n")
    resumed_config = write_fixture(
        tmp_path, "20260915-1212-member_b-B-TRAIN-60-contract", None
    )
    with pytest.raises(RunContractError, match="RESUME_ARTIFACT_HASH_MISMATCH"):
        execute_fixture(resumed_config, tmp_path / "third-runs", failed)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda value: value.update(extra=True), "CONFIG_FIELDS_MISMATCH"),
        (lambda value: value["training"].update(enabled=True), "MUST_NOT_TRAIN"),
        (
            lambda value: value["authorization"].update(formal_metrics_enabled=True),
            "FORMAL_METRICS_FORBIDDEN",
        ),
        (
            lambda value: value["authorization"].update(execution_status="APPROVED"),
            "EXECUTION_NOT_CONTRACT_TEST_ONLY",
        ),
    ],
)
def test_authority_and_schema_expansion_rejected(
    tmp_path: Path, mutation: object, message: str
) -> None:
    config = write_fixture(tmp_path, "20260915-1206-member_b-B-TRAIN-60-contract", None)
    value = json.loads(config.read_text("utf-8"))
    mutation(value)
    payload = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with pytest.raises(RunContractError, match=message):
        validate_config(payload)


def test_mutated_data_and_model_are_rejected_before_run(tmp_path: Path) -> None:
    config = write_fixture(tmp_path, "20260915-1207-member_b-B-TRAIN-60-contract", None)
    value = json.loads(config.read_text("utf-8"))
    Path(value["data"]["path"]).write_bytes(b"changed\n")
    with pytest.raises(RunContractError, match="DATA_SHA256_MISMATCH"):
        execute_fixture(config, tmp_path / "runs")
    assert not list((tmp_path / "runs").glob("2026*"))

    config = write_fixture(tmp_path, "20260915-1208-member_b-B-TRAIN-60-contract", None)
    value = json.loads(config.read_text("utf-8"))
    Path(value["model"]["asset_path"]).write_bytes(b"changed\n")
    with pytest.raises(RunContractError, match="MODEL_ASSET_SHA256_MISMATCH"):
        execute(
            config,
            tmp_path / "runs",
            repo_root=tmp_path,
            repository_probe=lambda _root: ("1" * 40, False),
        )


def test_floating_revision_and_actual_repository_drift_are_rejected(
    tmp_path: Path,
) -> None:
    config = write_fixture(tmp_path, "20260915-1213-member_b-B-TRAIN-60-contract", None)
    value = json.loads(config.read_text("utf-8"))
    value["model"]["revision"] = "main"
    payload = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with pytest.raises(RunContractError, match="MODEL_REVISION_NOT_APPROVED"):
        validate_config(payload)

    config = write_fixture(tmp_path, "20260915-1214-member_b-B-TRAIN-60-contract", None)
    with pytest.raises(RunContractError, match="GIT_COMMIT_MISMATCH"):
        execute(
            config,
            tmp_path / "runs",
            repo_root=tmp_path,
            repository_probe=lambda _root: ("2" * 40, False),
            model_reader=lambda model: Path(model["asset_path"]).read_bytes(),
        )
    with pytest.raises(RunContractError, match="ACTUAL_WORKTREE_DIRTY"):
        execute(
            config,
            tmp_path / "runs",
            repo_root=tmp_path,
            repository_probe=lambda _root: ("1" * 40, True),
            model_reader=lambda model: Path(model["asset_path"]).read_bytes(),
        )


@pytest.mark.parametrize("fault", ["stage", "manifest", "rename"])
def test_precommit_filesystem_faults_leave_no_owned_residue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    config = write_fixture(
        tmp_path, f"20260915-122{len(fault)}-member_b-B-TRAIN-60-contract", None
    )
    if fault == "stage":
        monkeypatch.setattr(
            runner,
            "_make_stage",
            lambda _stage: (_ for _ in ()).throw(OSError("stage")),
        )
    elif fault == "manifest":
        original_write = runner._write

        def fail_manifest(path: Path, payload: bytes) -> None:
            if path.name == "run_manifest.json":
                raise OSError("manifest")
            original_write(path, payload)

        monkeypatch.setattr(runner, "_write", fail_manifest)
    else:
        monkeypatch.setattr(
            runner,
            "_commit_stage",
            lambda _stage, _final: (_ for _ in ()).throw(OSError("rename")),
        )
    with pytest.raises(OSError, match=fault):
        execute_fixture(config, tmp_path / "runs")
    assert not list((tmp_path / "runs").glob(".*.claim"))
    assert not list((tmp_path / "runs").glob(".*.staging"))
    assert not list((tmp_path / "runs").glob("2026*"))


def test_postcommit_claim_cleanup_is_reconciled_without_reversing_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = write_fixture(tmp_path, "20260915-1220-member_b-B-TRAIN-60-contract", None)
    original_release = runner._release_claim
    monkeypatch.setattr(
        runner,
        "_release_claim",
        lambda _claim, _token: (_ for _ in ()).throw(OSError("cleanup")),
    )
    final = execute_fixture(config, tmp_path / "runs")
    assert (final / "SUCCESS.json").is_file()
    claim = tmp_path / "runs" / f".{final.name}.claim"
    assert claim.is_file()
    assert claim.read_bytes() == (final / "publication.json").read_bytes()

    monkeypatch.setattr(runner, "_release_claim", original_release)
    with pytest.raises(RunContractError, match="RUN_OUTPUT_ALREADY_EXISTS"):
        execute_fixture(config, tmp_path / "runs")
    assert not claim.exists()


def test_rename_success_then_exception_is_recognized_as_committed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = write_fixture(tmp_path, "20260915-1222-member_b-B-TRAIN-60-contract", None)
    original_commit = runner._commit_stage

    def commit_then_raise(stage: Path, final: Path) -> None:
        original_commit(stage, final)
        raise OSError("after commit")

    monkeypatch.setattr(runner, "_commit_stage", commit_then_raise)
    final = execute_fixture(config, tmp_path / "runs")
    assert (final / "SUCCESS.json").is_file()
    assert not (tmp_path / "runs" / f".{final.name}.claim").exists()


def test_cleanup_never_removes_foreign_claim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = write_fixture(tmp_path, "20260915-1221-member_b-B-TRAIN-60-contract", None)

    def replace_claim_then_fail(stage: Path) -> None:
        claim = stage.parent / f".{config.stem}.claim"
        claim.write_bytes(b"foreign\n")
        raise OSError("stage")

    monkeypatch.setattr(runner, "_make_stage", replace_claim_then_fail)
    with pytest.raises(RunContractError, match="RUN_CLAIM_OWNERSHIP_LOST"):
        execute_fixture(config, tmp_path / "runs")
    claim = tmp_path / "runs" / f".{config.stem}.claim"
    assert claim.read_bytes() == b"foreign\n"


def test_repository_probe_reads_actual_head_and_dirty_state(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.invalid"],
        check=True,
    )
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
    tracked = repo / "tracked.txt"
    tracked.write_text("clean\n", encoding="utf-8", newline="\n")
    subprocess.run(["git", "-C", str(repo), "add", "tracked.txt"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-q", "-m", "fixture"], check=True
    )
    expected = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip()
    assert _probe_repository(repo) == (expected, False)
    tracked.write_text("dirty\n", encoding="utf-8", newline="\n")
    assert _probe_repository(repo) == (expected, True)
