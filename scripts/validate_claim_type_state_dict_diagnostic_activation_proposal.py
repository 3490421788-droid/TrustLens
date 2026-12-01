"""Validate the diagnostic activation proposal without creating an activation."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import stat
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

activation_state = importlib.import_module(
    "scripts.claim_type_state_dict_diagnostic_activation"
)

DEFAULT_PROPOSAL = (
    PROJECT_ROOT
    / "configs/experiments/claim_type_state_dict_diagnostic_activation.proposal.json"
)
PROPOSAL_SHA256 = "5a953cf48f8c58ad43c234d76a4037a7be5a3a3d920bb6e8e257712b55d00561"
DIAGNOSTIC_PRODUCT_SHA = "3db305757d43b804f6ba63f59f663227bb2b5760"
DIAGNOSTIC_REVIEW_SHA = "643d9c3039f5a1819e134ca900cbd583d471af98"
DIAGNOSTIC_PROPOSAL_SHA256 = (
    "0a22d417be3ed6b24c6e77a9ab4109a8e6aa32a9d1a8027d99c96f7c9f0b6b0b"
)
DIAGNOSTIC_TOOL_SHA256 = (
    "02eec121d484f75c6b52fc7cbb60e13ab957cbf06ae28daa11e1f5d2b09ceae1"
)
ACTIVATION_FREEZE_MODULE_SHA256 = (
    "34317b295635be1bdb6ae8e9742861ad3d942ecdf38f18f364054772eed0feae"
)
MODEL_LOCK_SHA256 = "22054c7b26b51cf5132243dfbcee162b77c165c7504aa223bc80239b103d8c9c"


class DiagnosticActivationProposalError(ValueError):
    """The diagnostic activation request is not the exact reviewed proposal."""


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _is_link_or_reparse(path: Path) -> bool:
    try:
        metadata = path.lstat()
    except OSError:
        return True
    attributes = getattr(metadata, "st_file_attributes", 0)
    return path.is_symlink() or bool(
        attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


def expected_proposal() -> dict[str, Any]:
    return {
        "schema_version": "claim_type_state_dict_diagnostic_activation_proposal_v1",
        "task_id": "B-TRAIN-60-STATE-DICT-DIAGNOSTIC",
        "status": "PENDING_INDEPENDENT_DIAGNOSTIC_ACTIVATION_REVIEW",
        "purpose": "cpu_only_state_dict_structure_diagnostic",
        "diagnostic_product_sha": DIAGNOSTIC_PRODUCT_SHA,
        "diagnostic_review_sha": DIAGNOSTIC_REVIEW_SHA,
        "diagnostic_request": {
            "proposal_path": "configs/experiments/claim_type_state_dict_cpu_diagnostic.proposal.json",
            "proposal_sha256": DIAGNOSTIC_PROPOSAL_SHA256,
            "tool_path": "scripts/diagnose_claim_type_model_state.py",
            "tool_sha256": DIAGNOSTIC_TOOL_SHA256,
            "activation_freeze_module_path": "scripts/claim_type_state_dict_diagnostic_activation.py",
            "activation_freeze_module_sha256": ACTIVATION_FREEZE_MODULE_SHA256,
            "model_lock_sha256": MODEL_LOCK_SHA256,
            "model_member_count": 10,
        },
        "runtime": {
            "device": "cpu",
            "max_attempts": 1,
            "sample_access_allowed": False,
            "tokenizer_initialization_allowed": False,
            "cuda_initialization_allowed": False,
            "optimizer_creation_allowed": False,
            "forward_allowed": False,
            "backward_allowed": False,
            "metrics_allowed": False,
            "checkpoint_write_allowed": False,
        },
        "requested_activation": {
            "schema_version": "claim_type_state_dict_diagnostic_activation_v1",
            "proposal_sha256": DIAGNOSTIC_PROPOSAL_SHA256,
            "tool_sha256": DIAGNOSTIC_TOOL_SHA256,
            "model_lock_sha256": MODEL_LOCK_SHA256,
            "device": "cpu",
            "max_attempts": 1,
            "execution_authorized": True,
        },
        "production_state": {
            "activation_file_exists": False,
            "frozen_activation_sha256": None,
            "execution_authorized": False,
            "attempt_consumed": False,
        },
        "guardrails": {
            "real_model_access_performed": False,
            "sample_accessed": False,
            "tokenizer_initialized": False,
            "cuda_initialized": False,
            "optimizer_created": False,
            "forward_executed": False,
            "backward_executed": False,
            "metrics_calculated": False,
            "checkpoint_written": False,
            "second_smoke_executed": False,
            "training_started": False,
        },
    }


def _require_strict_match(actual: object, expected: object, path: str = "$") -> None:
    if type(actual) is not type(expected):
        raise DiagnosticActivationProposalError(
            f"DIAGNOSTIC_ACTIVATION_PROPOSAL_SCOPE_MISMATCH:TYPE:{path}"
        )
    if isinstance(expected, dict):
        if set(actual) != set(expected):
            raise DiagnosticActivationProposalError(
                f"DIAGNOSTIC_ACTIVATION_PROPOSAL_SCOPE_MISMATCH:FIELDS:{path}"
            )
        for key, expected_value in expected.items():
            _require_strict_match(actual[key], expected_value, f"{path}.{key}")
        return
    if isinstance(expected, list):
        if len(actual) != len(expected):
            raise DiagnosticActivationProposalError(
                f"DIAGNOSTIC_ACTIVATION_PROPOSAL_SCOPE_MISMATCH:LENGTH:{path}"
            )
        for index, (actual_value, expected_value) in enumerate(
            zip(actual, expected, strict=True)
        ):
            _require_strict_match(actual_value, expected_value, f"{path}[{index}]")
        return
    if actual != expected:
        raise DiagnosticActivationProposalError(
            f"DIAGNOSTIC_ACTIVATION_PROPOSAL_SCOPE_MISMATCH:VALUE:{path}"
        )


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise DiagnosticActivationProposalError(
                "DIAGNOSTIC_ACTIVATION_PROPOSAL_SCOPE_MISMATCH:DUPLICATE_FIELD"
            )
        value[key] = item
    return value


def _validate_payload(payload: bytes, expected_sha256: str) -> dict[str, Any]:
    if _sha256(payload) != expected_sha256:
        raise DiagnosticActivationProposalError(
            "DIAGNOSTIC_ACTIVATION_PROPOSAL_SHA256_MISMATCH"
        )
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DiagnosticActivationProposalError(
            "DIAGNOSTIC_ACTIVATION_PROPOSAL_NOT_UTF8"
        ) from exc
    if "\r" in text or not text.endswith("\n"):
        raise DiagnosticActivationProposalError(
            "DIAGNOSTIC_ACTIVATION_PROPOSAL_NOT_UTF8_LF"
        )
    try:
        value = json.loads(text, object_pairs_hook=_unique_object)
    except json.JSONDecodeError as exc:
        raise DiagnosticActivationProposalError(
            "DIAGNOSTIC_ACTIVATION_PROPOSAL_INVALID_JSON"
        ) from exc
    _require_strict_match(value, expected_proposal())
    if activation_state.FROZEN_DIAGNOSTIC_ACTIVATION_SHA256 is not None:
        raise DiagnosticActivationProposalError(
            "DIAGNOSTIC_PRODUCTION_ACTIVATION_ALREADY_FROZEN"
        )
    return value


def validate(path: Path = DEFAULT_PROPOSAL) -> dict[str, object]:
    if _is_link_or_reparse(path) or not path.is_file():
        raise DiagnosticActivationProposalError(
            "DIAGNOSTIC_ACTIVATION_PROPOSAL_NOT_REGULAR_FILE"
        )
    payload = path.read_bytes()
    value = _validate_payload(payload, PROPOSAL_SHA256)
    return {
        "status": "VALID_DIAGNOSTIC_ACTIVATION_PROPOSAL_NOT_ACTIVATED",
        "sha256": _sha256(payload),
        "size_bytes": len(payload),
        "diagnostic_product_sha": value["diagnostic_product_sha"],
        "diagnostic_review_sha": value["diagnostic_review_sha"],
        "production_execution_authorized": False,
        "actual_execution_performed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proposal", nargs="?", type=Path, default=DEFAULT_PROPOSAL)
    args = parser.parse_args()
    print(json.dumps(validate(args.proposal), sort_keys=True))


if __name__ == "__main__":
    main()
