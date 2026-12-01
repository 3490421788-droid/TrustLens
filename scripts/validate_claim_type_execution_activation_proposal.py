"""Validate the exact claim-type execution activation proposal without executing it."""

from __future__ import annotations

import argparse
import hashlib
import json
import stat
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts import claim_type_macbert_backend as backend

DEFAULT_PROPOSAL = (
    REPO
    / "configs/experiments/claim_type_two_sample_execution_activation.proposal.json"
)
PROPOSAL_SHA256 = "cc98321c0e8ca5d5eecb6e54d6638452d5f5f1c92d927bb807ff79f0c34fb768"
BACKEND_PRODUCT_SHA = "95c61babd8e32a87943d08dd858ee86a08e7c41f"
BACKEND_REVIEW_SHA = "57021937462d894eceda739854d453c0cc5242c7"


class ActivationProposalError(ValueError):
    """The proposal is not the exact independently reviewable request."""


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _is_link_or_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return True
    return path.is_symlink() or bool(
        getattr(info, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


def expected_proposal() -> dict[str, Any]:
    return {
        "schema_version": "claim_type_two_sample_execution_activation_proposal_v1",
        "task_id": "B-TRAIN-60",
        "status": "PENDING_INDEPENDENT_EXECUTION_ACTIVATION_REVIEW",
        "purpose": "supervised_claim_type_training_smoke",
        "backend_product_sha": BACKEND_PRODUCT_SHA,
        "backend_review_sha": BACKEND_REVIEW_SHA,
        "request": {
            "proposal_sha256": backend.PROPOSAL_SHA256,
            "proposal_review_sha": backend.A_PROPOSAL_REVIEW_SHA,
        },
        "data": {
            "dataset_role": "development_pipeline_smoke",
            "sha256": backend.DATASET_SHA256,
            "review_sha": backend.DATA_REVIEW_SHA,
        },
        "model": {
            "name": "hfl/chinese-macbert-base",
            "revision": backend.MODEL_REVISION,
            "lock_sha256": backend.MODEL_LOCK_SHA256,
            "license_review_sha": backend.MODEL_LICENSE_REVIEW_SHA,
        },
        "selected_samples": [
            {"sample_id": sample_id, "text_sha256": digest}
            for sample_id, digest in backend.SELECTORS
        ],
        "runtime": dict(backend.RUNTIME),
        "requested_activation": {
            "schema_version": "claim_type_two_sample_execution_activation_v1",
            "status": "APPROVED_RESTRICTED_EXECUTION",
            "execution_authorized": True,
            "execution_activation_review_sha": None,
        },
        "production_state": {
            "frozen_activation_sha256": None,
            "execution_authorized": False,
        },
        "guardrails": {
            "actual_execution_performed": False,
            "training_started": False,
            "formal_metrics_computed": False,
            "checkpoint_written": False,
            "blind_test_material_accessed": False,
        },
    }


def _require_strict_match(actual: Any, expected: Any, path: str = "$") -> None:
    if type(actual) is not type(expected):
        raise ActivationProposalError(f"ACTIVATION_PROPOSAL_SCOPE_MISMATCH:TYPE:{path}")
    if isinstance(expected, dict):
        if set(actual) != set(expected):
            raise ActivationProposalError(
                f"ACTIVATION_PROPOSAL_SCOPE_MISMATCH:FIELDS:{path}"
            )
        for key, expected_value in expected.items():
            _require_strict_match(actual[key], expected_value, f"{path}.{key}")
        return
    if isinstance(expected, list):
        if len(actual) != len(expected):
            raise ActivationProposalError(
                f"ACTIVATION_PROPOSAL_SCOPE_MISMATCH:LENGTH:{path}"
            )
        for index, (actual_value, expected_value) in enumerate(
            zip(actual, expected, strict=True)
        ):
            _require_strict_match(actual_value, expected_value, f"{path}[{index}]")
        return
    if actual != expected:
        raise ActivationProposalError(
            f"ACTIVATION_PROPOSAL_SCOPE_MISMATCH:VALUE:{path}"
        )


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ActivationProposalError(
                "ACTIVATION_PROPOSAL_SCOPE_MISMATCH:DUPLICATE_FIELD"
            )
        value[key] = item
    return value


def _validate_payload(payload: bytes, expected_sha256: str) -> dict[str, Any]:
    if _sha256(payload) != expected_sha256:
        raise ActivationProposalError("ACTIVATION_PROPOSAL_SHA256_MISMATCH")
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ActivationProposalError("ACTIVATION_PROPOSAL_NOT_UTF8") from exc
    if "\r" in text or not text.endswith("\n"):
        raise ActivationProposalError("ACTIVATION_PROPOSAL_NOT_UTF8_LF")
    try:
        value = json.loads(text, object_pairs_hook=_unique_object)
    except json.JSONDecodeError as exc:
        raise ActivationProposalError("ACTIVATION_PROPOSAL_INVALID_JSON") from exc
    _require_strict_match(value, expected_proposal())
    if backend.FROZEN_ACTIVATION_SHA256 is not None:
        raise ActivationProposalError("PRODUCTION_ACTIVATION_ALREADY_FROZEN")
    return value


def validate(path: Path = DEFAULT_PROPOSAL) -> dict[str, Any]:
    if _is_link_or_reparse(path) or not path.is_file():
        raise ActivationProposalError("ACTIVATION_PROPOSAL_NOT_REGULAR_FILE")
    payload = path.read_bytes()
    value = _validate_payload(payload, PROPOSAL_SHA256)
    return {
        "status": "VALID_PROPOSAL_NOT_ACTIVATED",
        "sha256": _sha256(payload),
        "size_bytes": len(payload),
        "backend_product_sha": value["backend_product_sha"],
        "backend_review_sha": value["backend_review_sha"],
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
