"""Validate final claim-type activation bytes without freezing or executing them."""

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
from scripts.validate_claim_type_execution_activation_proposal import (
    ActivationProposalError,
    _require_strict_match,
    _unique_object,
)

DEFAULT_ACTIVATION = (
    REPO / "configs/experiments/claim_type_two_sample_execution_activation.json"
)
ACTIVATION_SHA256 = "69c4f8dce574ce3a0a28d8549814015c90b9754ce6fcc88d19f94d44cb15f203"
BACKEND_PRODUCT_SHA = "95c61babd8e32a87943d08dd858ee86a08e7c41f"
BACKEND_REVIEW_SHA = "57021937462d894eceda739854d453c0cc5242c7"
EXECUTION_ACTIVATION_REVIEW_SHA = "63d6c5d5b82c73953add252b9d5ac28f03055f9e"


class FinalActivationError(ValueError):
    """The final activation candidate is unsafe, drifted, or already frozen."""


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


def expected_activation() -> dict[str, Any]:
    return {
        "schema_version": "claim_type_two_sample_execution_activation_v1",
        "task_id": "B-TRAIN-60",
        "status": "APPROVED_RESTRICTED_EXECUTION",
        "purpose": "supervised_claim_type_training_smoke",
        "backend_product_sha": BACKEND_PRODUCT_SHA,
        "proposal_sha256": backend.PROPOSAL_SHA256,
        "proposal_review_sha": backend.A_PROPOSAL_REVIEW_SHA,
        "backend_review_sha": BACKEND_REVIEW_SHA,
        "execution_activation_review_sha": EXECUTION_ACTIVATION_REVIEW_SHA,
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
        "execution_authorized": True,
    }


def _validate_payload(payload: bytes, expected_sha256: str) -> dict[str, Any]:
    if _sha256(payload) != expected_sha256:
        raise FinalActivationError("FINAL_ACTIVATION_SHA256_MISMATCH")
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FinalActivationError("FINAL_ACTIVATION_NOT_UTF8") from exc
    if "\r" in text or not text.endswith("\n"):
        raise FinalActivationError("FINAL_ACTIVATION_NOT_UTF8_LF")
    try:
        value = json.loads(text, object_pairs_hook=_unique_object)
        _require_strict_match(value, expected_activation())
    except ActivationProposalError as exc:
        raise FinalActivationError(
            str(exc).replace("ACTIVATION_PROPOSAL", "FINAL_ACTIVATION")
        ) from exc
    except json.JSONDecodeError as exc:
        raise FinalActivationError("FINAL_ACTIVATION_INVALID_JSON") from exc
    if backend.FROZEN_ACTIVATION_SHA256 is not None:
        raise FinalActivationError("FINAL_ACTIVATION_ALREADY_FROZEN")
    try:
        backend._validate_activation(value)
    except backend.MacBertBackendError as exc:
        raise FinalActivationError(
            "FINAL_ACTIVATION_BACKEND_CONTRACT_MISMATCH"
        ) from exc
    return value


def validate(path: Path = DEFAULT_ACTIVATION) -> dict[str, Any]:
    if _is_link_or_reparse(path) or not path.is_file():
        raise FinalActivationError("FINAL_ACTIVATION_NOT_REGULAR_FILE")
    payload = path.read_bytes()
    value = _validate_payload(payload, ACTIVATION_SHA256)
    return {
        "status": "VALID_FINAL_ACTIVATION_NOT_FROZEN",
        "sha256": _sha256(payload),
        "size_bytes": len(payload),
        "execution_activation_review_sha": value["execution_activation_review_sha"],
        "candidate_execution_authorized": True,
        "production_execution_authorized": False,
        "actual_execution_performed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("activation", nargs="?", type=Path, default=DEFAULT_ACTIVATION)
    args = parser.parse_args()
    print(json.dumps(validate(args.activation), sort_keys=True))


if __name__ == "__main__":
    main()
