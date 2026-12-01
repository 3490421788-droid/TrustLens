"""Fail-closed claim-type training run transaction.

The built-in backend is a contract probe only.  It exercises snapshots,
checkpoints, failure publication and resume without loading a model or producing
metrics.  A real model backend must be added and independently activated later.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import stat
import subprocess
import uuid
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from scripts.validate_claim_training_model_snapshot import (
    EXPECTED_METADATA,
    FROZEN_LOCK_SHA256,
    load_lock,
)

SCHEMA_VERSION = "claim_type_training_runner_v1"
RUN_ID = re.compile(r"[0-9]{8}-[0-9]{4}-[a-z0-9_-]+-B-TRAIN-60-[a-z0-9_-]+")
SHA256 = re.compile(r"[0-9a-f]{64}")
GIT_SHA = re.compile(r"[0-9a-f]{40}")
ROOT_FIELDS = {
    "schema_version",
    "run_id",
    "task_id",
    "owner",
    "purpose",
    "code",
    "data",
    "model",
    "training",
    "backend",
    "authorization",
}


class RunContractError(RuntimeError):
    """The run cannot start or complete under the frozen contract."""


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _json_bytes(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _is_link_or_reparse(path: Path) -> bool:
    try:
        metadata = path.lstat()
    except OSError:
        return False
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    attributes = getattr(metadata, "st_file_attributes", 0)
    return path.is_symlink() or bool(attributes & reparse_flag)


def _read_owned(path: Path, expected_sha256: str, label: str) -> bytes:
    if _is_link_or_reparse(path) or not path.is_file():
        raise RunContractError(f"{label}_NOT_REGULAR_FILE")
    payload = path.read_bytes()
    if _sha256(payload) != expected_sha256:
        raise RunContractError(f"{label}_SHA256_MISMATCH")
    return payload


def _exact(mapping: object, fields: set[str], label: str) -> Mapping[str, Any]:
    if not isinstance(mapping, dict):
        raise RunContractError(f"{label}_NOT_OBJECT")
    actual = set(mapping)
    if actual != fields:
        raise RunContractError(
            f"{label}_FIELDS_MISMATCH missing={sorted(fields - actual)} "
            f"unknown={sorted(actual - fields)}"
        )
    return mapping


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise RunContractError(f"{label}_INVALID")
    return value


def _integer(value: object, label: str, *, minimum: int = 0) -> int:
    if type(value) is not int or value < minimum:
        raise RunContractError(f"{label}_INVALID")
    return value


def validate_config(payload: bytes) -> dict[str, Any]:
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RunContractError("CONFIG_NOT_UTF8") from exc
    if "\r" in text or not text.endswith("\n"):
        raise RunContractError("CONFIG_NOT_UTF8_LF")
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise RunContractError("CONFIG_INVALID_JSON") from exc
    root = dict(_exact(value, ROOT_FIELDS, "CONFIG"))
    if root["schema_version"] != SCHEMA_VERSION:
        raise RunContractError("CONFIG_SCHEMA_UNSUPPORTED")
    if not isinstance(root["run_id"], str) or RUN_ID.fullmatch(root["run_id"]) is None:
        raise RunContractError("RUN_ID_INVALID")
    if root["task_id"] != "B-TRAIN-60" or root["owner"] != "member_b":
        raise RunContractError("RUN_IDENTITY_INVALID")
    if root["purpose"] != "training_contract_smoke":
        raise RunContractError("PURPOSE_NOT_CONTRACT_SMOKE")

    code = _exact(root["code"], {"git_commit", "dirty_worktree"}, "CODE")
    if (
        not isinstance(code["git_commit"], str)
        or GIT_SHA.fullmatch(code["git_commit"]) is None
    ):
        raise RunContractError("GIT_COMMIT_INVALID")
    if code["dirty_worktree"] is not False:
        raise RunContractError("DIRTY_WORKTREE_FORBIDDEN")

    data = _exact(
        root["data"], {"path", "sha256", "sample_count", "dataset_role"}, "DATA"
    )
    _text(data["path"], "DATA_PATH")
    if not isinstance(data["sha256"], str) or SHA256.fullmatch(data["sha256"]) is None:
        raise RunContractError("DATA_SHA256_INVALID")
    _integer(data["sample_count"], "DATA_SAMPLE_COUNT", minimum=1)
    if data["dataset_role"] != "development_pipeline_smoke":
        raise RunContractError("DATASET_ROLE_FORBIDDEN")

    model = _exact(
        root["model"],
        {
            "name",
            "revision",
            "asset_path",
            "asset_sha256",
            "model_lock_path",
            "model_lock_sha256",
            "license_review_sha",
        },
        "MODEL",
    )
    for field in ("asset_path", "model_lock_path"):
        _text(model[field], f"MODEL_{field.upper()}")
    if model["name"] != EXPECTED_METADATA["name"]:
        raise RunContractError("MODEL_NAME_NOT_APPROVED")
    if model["revision"] != EXPECTED_METADATA["model_revision"]:
        raise RunContractError("MODEL_REVISION_NOT_APPROVED")
    if (
        not isinstance(model["asset_sha256"], str)
        or SHA256.fullmatch(model["asset_sha256"]) is None
    ):
        raise RunContractError("MODEL_ASSET_SHA256_INVALID")
    if model["model_lock_sha256"] != FROZEN_LOCK_SHA256:
        raise RunContractError("MODEL_LOCK_SHA256_NOT_APPROVED")
    if model["license_review_sha"] != EXPECTED_METADATA["license_review_sha"]:
        raise RunContractError("MODEL_LICENSE_REVIEW_SHA_NOT_APPROVED")

    training = _exact(
        root["training"], {"enabled", "epochs", "checkpoint_interval"}, "TRAINING"
    )
    if training["enabled"] is not False:
        raise RunContractError("CONTRACT_SMOKE_MUST_NOT_TRAIN")
    epochs = _integer(training["epochs"], "TRAINING_EPOCHS", minimum=2)
    interval = _integer(
        training["checkpoint_interval"], "CHECKPOINT_INTERVAL", minimum=1
    )
    if interval > epochs:
        raise RunContractError("CHECKPOINT_INTERVAL_INVALID")

    backend = _exact(root["backend"], {"kind", "fail_after_epoch"}, "BACKEND")
    if backend["kind"] != "contract_probe":
        raise RunContractError("BACKEND_NOT_APPROVED")
    fail_after = backend["fail_after_epoch"]
    if fail_after is not None:
        _integer(fail_after, "FAIL_AFTER_EPOCH", minimum=1)
        if fail_after >= epochs:
            raise RunContractError("FAIL_AFTER_EPOCH_INVALID")

    authorization = _exact(
        root["authorization"],
        {"execution_status", "review_sha", "formal_metrics_enabled"},
        "AUTHORIZATION",
    )
    if authorization["execution_status"] != "CONTRACT_TEST_ONLY":
        raise RunContractError("EXECUTION_NOT_CONTRACT_TEST_ONLY")
    if authorization["review_sha"] is not None:
        raise RunContractError("CONTRACT_TEST_REVIEW_SHA_MUST_BE_NULL")
    if authorization["formal_metrics_enabled"] is not False:
        raise RunContractError("FORMAL_METRICS_FORBIDDEN")
    return root


def _write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(payload)


def _checkpoint(stage: Path, epoch: int) -> tuple[str, str]:
    relative = f"checkpoints/epoch-{epoch:04d}.json"
    payload = _json_bytes(
        {
            "backend": "contract_probe",
            "epoch": epoch,
            "formal_metrics": False,
            "model_training_performed": False,
        }
    )
    _write(stage / relative, payload)
    return relative, _sha256(payload)


def _artifact_hashes(stage: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for path in sorted(stage.rglob("*")):
        if path.is_file() and path.name != "run_manifest.json":
            relative = path.relative_to(stage).as_posix()
            result[relative] = _sha256(path.read_bytes())
    return result


def _load_resume(resume_from: Path, compatibility_sha256: str) -> tuple[int, str]:
    failure_path = resume_from / "FAILURE.json"
    manifest_path = resume_from / "run_manifest.json"
    if (
        _is_link_or_reparse(resume_from)
        or not failure_path.is_file()
        or not manifest_path.is_file()
    ):
        raise RunContractError("RESUME_SOURCE_INVALID")
    try:
        failure_bytes = failure_path.read_bytes()
        manifest_bytes = manifest_path.read_bytes()
        if b"\r" in failure_bytes or b"\r" in manifest_bytes:
            raise RunContractError("RESUME_RECEIPT_NOT_UTF8_LF")
        failure = json.loads(failure_bytes.decode("utf-8"))
        manifest = json.loads(manifest_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RunContractError("RESUME_RECEIPT_INVALID") from exc
    _exact(
        failure,
        {
            "created_at",
            "failed_stage",
            "failure_code",
            "last_checkpoint",
            "owner",
            "recommended_action",
            "recoverable",
            "run_id",
            "schema_version",
        },
        "RESUME_FAILURE",
    )
    _exact(
        manifest,
        {
            "artifacts",
            "config_sha256",
            "data_sha256",
            "ended_at",
            "exit_code",
            "formal_metrics",
            "git_commit",
            "known_limitations",
            "model_revision",
            "model_training_performed",
            "parent_run",
            "resume_compatibility_sha256",
            "run_id",
            "sample_count",
            "schema_version",
            "started_at",
            "status",
        },
        "RESUME_MANIFEST",
    )
    if (
        failure.get("run_id") != resume_from.name
        or manifest.get("run_id") != resume_from.name
    ):
        raise RunContractError("RESUME_RUN_ID_MISMATCH")
    if failure.get("recoverable") is not True or manifest.get("status") != "failed":
        raise RunContractError("RESUME_SOURCE_NOT_RECOVERABLE")
    if manifest.get("resume_compatibility_sha256") != compatibility_sha256:
        raise RunContractError("RESUME_CONTRACT_MISMATCH")
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, dict) or not artifacts:
        raise RunContractError("RESUME_ARTIFACTS_INVALID")
    actual: set[str] = set()
    for path in resume_from.rglob("*"):
        if _is_link_or_reparse(path):
            raise RunContractError("RESUME_SYMLINK_FORBIDDEN")
        if path.is_file() and path != manifest_path:
            actual.add(path.relative_to(resume_from).as_posix())
    if actual != set(artifacts):
        raise RunContractError("RESUME_MEMBER_SET_MISMATCH")
    for member, expected in artifacts.items():
        if (
            not isinstance(member, str)
            or not isinstance(expected, str)
            or SHA256.fullmatch(expected) is None
            or _sha256((resume_from / member).read_bytes()) != expected
        ):
            raise RunContractError("RESUME_ARTIFACT_HASH_MISMATCH")
    relative = failure.get("last_checkpoint")
    if not isinstance(relative, str) or relative not in artifacts:
        raise RunContractError("RESUME_CHECKPOINT_UNREGISTERED")
    checkpoint = resume_from / relative
    payload = _read_owned(checkpoint, artifacts[relative], "RESUME_CHECKPOINT")
    value = json.loads(payload.decode("utf-8"))
    return _integer(value.get("epoch"), "RESUME_EPOCH", minimum=1), relative


def _compatibility_sha(config: Mapping[str, Any]) -> str:
    stable = dict(config)
    stable.pop("run_id")
    backend = dict(stable["backend"])
    backend["fail_after_epoch"] = None
    stable["backend"] = backend
    return _sha256(_json_bytes(stable))


def _probe_repository(repo_root: Path) -> tuple[str, bool]:
    if _is_link_or_reparse(repo_root) or not repo_root.is_dir():
        raise RunContractError("REPO_ROOT_INVALID")

    def run_git(*args: str) -> str:
        try:
            result = subprocess.run(
                ["git", "-C", str(repo_root), *args],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except (OSError, subprocess.CalledProcessError, UnicodeDecodeError) as exc:
            raise RunContractError("REPOSITORY_PROBE_FAILED") from exc
        return result.stdout.strip()

    head = run_git("rev-parse", "HEAD")
    if GIT_SHA.fullmatch(head) is None:
        raise RunContractError("REPOSITORY_HEAD_INVALID")
    dirty = bool(run_git("status", "--porcelain", "--untracked-files=normal"))
    return head, dirty


def _read_bound_model(model: Mapping[str, Any]) -> bytes:
    lock, _ = load_lock(
        Path(model["model_lock_path"]), expected_sha256=model["model_lock_sha256"]
    )
    if (
        lock["name"] != model["name"]
        or lock["model_revision"] != model["revision"]
        or lock["license_review_sha"] != model["license_review_sha"]
    ):
        raise RunContractError("MODEL_LOCK_BINDING_MISMATCH")
    weight = next(
        (row for row in lock["files"] if row.get("path") == "pytorch_model.bin"),
        None,
    )
    if not isinstance(weight, dict) or weight.get("sha256") != model["asset_sha256"]:
        raise RunContractError("MODEL_ASSET_NOT_IN_APPROVED_LOCK")
    return _read_owned(Path(model["asset_path"]), model["asset_sha256"], "MODEL_ASSET")


def _claim_token(transaction_id: str, stage: Path) -> bytes:
    return _json_bytes(
        {
            "schema_version": "claim_training_publication_v1",
            "stage_name": stage.name,
            "transaction_id": transaction_id,
        }
    )


def _require_owned_claim(claim: Path, token: bytes) -> None:
    if not claim.is_file() or claim.read_bytes() != token:
        raise RunContractError("RUN_CLAIM_OWNERSHIP_LOST")


def _release_claim(claim: Path, token: bytes) -> None:
    _require_owned_claim(claim, token)
    claim.unlink()


def _make_stage(stage: Path) -> None:
    stage.mkdir()


def _commit_stage(stage: Path, final: Path) -> None:
    stage.replace(final)


def _cleanup_precommit(stage: Path, claim: Path, token: bytes) -> None:
    _require_owned_claim(claim, token)
    if stage.exists():
        if stage.is_symlink() or not stage.is_dir():
            raise RunContractError("RUN_STAGING_RECOVERY_REQUIRED")
        shutil.rmtree(stage)
    _release_claim(claim, token)


def _reconcile_committed_claim(final: Path, claim: Path) -> None:
    if not claim.exists():
        return
    token = claim.read_bytes()
    marker = final / "publication.json"
    if not marker.is_file() or marker.read_bytes() != token:
        raise RunContractError("COMMITTED_CLAIM_RECOVERY_REQUIRED")
    _release_claim(claim, token)


def _publication_committed(final: Path, token: bytes) -> bool:
    marker = final / "publication.json"
    try:
        return final.is_dir() and marker.is_file() and marker.read_bytes() == token
    except OSError:
        return False


def execute(
    config_path: Path,
    output_root: Path,
    resume_from: Path | None = None,
    *,
    repo_root: Path,
    repository_probe: Any = _probe_repository,
    model_reader: Any = _read_bound_model,
) -> Path:
    if _is_link_or_reparse(config_path) or not config_path.is_file():
        raise RunContractError("CONFIG_NOT_REGULAR_FILE")
    config_path = config_path.resolve()
    config_bytes = config_path.read_bytes()
    config = validate_config(config_bytes)
    actual_head, is_dirty = repository_probe(repo_root.resolve())
    if actual_head != config["code"]["git_commit"]:
        raise RunContractError("GIT_COMMIT_MISMATCH")
    if is_dirty:
        raise RunContractError("ACTUAL_WORKTREE_DIRTY")
    run_id = config["run_id"]
    output_root = output_root.resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    final = output_root / run_id
    claim = output_root / f".{run_id}.claim"
    if final.exists():
        _reconcile_committed_claim(final, claim)
        raise RunContractError("RUN_OUTPUT_ALREADY_EXISTS")
    data = config["data"]
    model = config["model"]
    # Own the exact bytes before claiming a run ID.  The backend only receives
    # these snapshots, never a path that can change after preflight.
    data_bytes = _read_owned(Path(data["path"]), data["sha256"], "DATA")
    model_bytes = model_reader(model)
    compatibility = _compatibility_sha(config)
    parent_run: str | None = None
    start_epoch = 1
    if resume_from is not None:
        if _is_link_or_reparse(resume_from):
            raise RunContractError("RESUME_SOURCE_INVALID")
        resume_from = resume_from.resolve()
        completed_epoch, _ = _load_resume(resume_from, compatibility)
        start_epoch = completed_epoch + 1
        parent_run = resume_from.name

    stage = output_root / f".{run_id}.{uuid.uuid4().hex}.staging"
    transaction_id = uuid.uuid4().hex
    token = _claim_token(transaction_id, stage)
    try:
        with claim.open("xb") as stream:
            stream.write(token)
    except FileExistsError as exc:
        raise RunContractError("RUN_ID_ALREADY_CLAIMED") from exc

    started_at = _now()
    last_checkpoint: str | None = None
    committed = False
    try:
        _make_stage(stage)
        for directory in ("charts", "checkpoints", "artifacts", "snapshots"):
            (stage / directory).mkdir()
        _write(stage / "config.json", config_bytes)
        _write(stage / "snapshots/data.jsonl", data_bytes)
        _write(stage / "snapshots/model.asset", model_bytes)
        _write(stage / "stdout.log", b"")
        _write(stage / "stderr.log", b"")
        try:
            epochs = config["training"]["epochs"]
            fail_after = config["backend"]["fail_after_epoch"]
            stdout = stage / "stdout.log"
            for epoch in range(start_epoch, epochs + 1):
                with stdout.open("ab") as stream:
                    stream.write(f"contract probe epoch={epoch}\n".encode())
                last_checkpoint, _ = _checkpoint(stage, epoch)
                if fail_after == epoch:
                    raise RunContractError("CONTRACT_PROBE_INTERRUPTED")

            _write(
                stage / "metrics.json",
                _json_bytes({"formal_metrics": False, "values": {}}),
            )
            _write(
                stage / "system_metrics.jsonl",
                (
                    json.dumps({"phase": "contract_probe", "sampled_at": _now()}) + "\n"
                ).encode("utf-8"),
            )
            _write(stage / "predictions.jsonl", b"")
            _write(
                stage / "SUCCESS.json",
                _json_bytes(
                    {
                        "completed_at": _now(),
                        "formal_metrics": False,
                        "model_training_performed": False,
                        "status": "contract_smoke_passed",
                    }
                ),
            )
            status = "succeeded"
            exit_code = 0
        except Exception as exc:  # noqa: BLE001 - backend failure must become FAILURE.json
            with (stage / "stderr.log").open("ab") as stream:
                stream.write((f"{type(exc).__name__}: {exc}\n").encode())
            _write(
                stage / "FAILURE.json",
                _json_bytes(
                    {
                        "created_at": _now(),
                        "failed_stage": "contract_probe",
                        "failure_code": "INTERRUPTED",
                        "last_checkpoint": last_checkpoint,
                        "owner": "member_b",
                        "recommended_action": "resume once with a new run_id and fail_after_epoch=null",
                        "recoverable": last_checkpoint is not None,
                        "run_id": run_id,
                        "schema_version": "1.0",
                    }
                ),
            )
            status = "failed"
            exit_code = 1
        _write(stage / "publication.json", token)
        manifest = {
            "artifacts": _artifact_hashes(stage),
            "config_sha256": _sha256(config_bytes),
            "data_sha256": config["data"]["sha256"],
            "ended_at": _now(),
            "exit_code": exit_code,
            "formal_metrics": False,
            "git_commit": config["code"]["git_commit"],
            "known_limitations": [
                "contract probe only",
                "no model loaded or trained",
                "no formal metric calculated",
            ],
            "model_revision": config["model"]["revision"],
            "model_training_performed": False,
            "parent_run": parent_run,
            "resume_compatibility_sha256": compatibility,
            "run_id": run_id,
            "sample_count": config["data"]["sample_count"],
            "schema_version": "1.0",
            "started_at": started_at,
            "status": status,
        }
        _write(stage / "run_manifest.json", _json_bytes(manifest))
        _require_owned_claim(claim, token)
        if final.exists():
            raise RunContractError("RUN_OUTPUT_CHANGED_BEFORE_PUBLICATION")
        _commit_stage(stage, final)
        committed = True
    except Exception:
        committed = _publication_committed(final, token)
        if not committed:
            _cleanup_precommit(stage, claim, token)
            raise
    try:
        _release_claim(claim, token)
    except (OSError, RunContractError):
        # The atomic rename is the commit point.  The identical token in the
        # final publication marker makes this a verifiable cleanup debt; the
        # next invocation reconciles it before any model access.
        pass
    return final


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--resume-from", type=Path)
    args = parser.parse_args()
    try:
        result = execute(
            args.config, args.output_root, args.resume_from, repo_root=args.repo_root
        )
    except RunContractError as exc:
        parser.error(str(exc))
    manifest = json.loads((result / "run_manifest.json").read_text("utf-8"))
    print(json.dumps({"run_dir": str(result), "status": manifest["status"]}))
    raise SystemExit(manifest["exit_code"])


if __name__ == "__main__":
    main()
