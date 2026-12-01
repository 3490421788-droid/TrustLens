"""CPU-only state-dict structure diagnostic gated by a separate activation.

The reviewed product deliberately keeps the diagnostic activation unset.  The
pure comparison helpers are testable with synthetic metadata, while the real
model path fails before reading proposal, activation, lock, model, or runtime
dependencies until A approves a new diagnostic activation.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import io
import json
import os
import re
import stat
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

backend = importlib.import_module("scripts.claim_type_macbert_backend")
activation_state = importlib.import_module(
    "scripts.claim_type_state_dict_diagnostic_activation"
)
FROZEN_DIAGNOSTIC_ACTIVATION_SHA256 = (
    activation_state.FROZEN_DIAGNOSTIC_ACTIVATION_SHA256
)

SHA256 = re.compile(r"[0-9a-f]{64}")
DEFAULT_ATTEMPT_STATE_ROOT = (
    PROJECT_ROOT / "output" / "claim_type_state_dict_diagnostic_attempts"
)
META_FIELDS = {"shape", "dtype"}
REPORT_FIELDS = {
    "schema_version",
    "status",
    "missing_keys",
    "unexpected_keys",
    "shape_dtype_mismatches",
    "counts",
    "tensor_values_output",
    "sample_accessed",
    "tokenizer_initialized",
    "cuda_initialized",
    "optimizer_created",
    "forward_executed",
    "backward_executed",
    "metrics_calculated",
    "checkpoint_written",
}


class ClaimStateDiagnosticError(RuntimeError):
    """Fail-closed diagnostic contract error."""


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ClaimStateDiagnosticError("DIAGNOSTIC_JSON_DUPLICATE_FIELD")
        value[key] = item
    return value


def _read_exact_json(path: Path, expected_sha256: str, label: str) -> dict[str, Any]:
    if SHA256.fullmatch(expected_sha256) is None:
        raise ClaimStateDiagnosticError(f"{label}_SHA256_INVALID")
    if path.is_symlink() or not path.is_file():
        raise ClaimStateDiagnosticError(f"{label}_NOT_REGULAR_FILE")
    payload = path.read_bytes()
    if _sha256(payload) != expected_sha256:
        raise ClaimStateDiagnosticError(f"{label}_SHA256_MISMATCH")
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ClaimStateDiagnosticError(f"{label}_NOT_UTF8") from exc
    if "\r" in text or not text.endswith("\n"):
        raise ClaimStateDiagnosticError(f"{label}_NOT_UTF8_LF")
    try:
        value = json.loads(text, object_pairs_hook=_unique_object)
    except json.JSONDecodeError as exc:
        raise ClaimStateDiagnosticError(f"{label}_INVALID_JSON") from exc
    if not isinstance(value, dict):
        raise ClaimStateDiagnosticError(f"{label}_NOT_OBJECT")
    return value


def _require_strict_match(actual: object, expected: object, path: str = "$") -> None:
    if type(actual) is not type(expected):
        raise ClaimStateDiagnosticError(f"DIAGNOSTIC_TYPE_MISMATCH:{path}")
    if isinstance(expected, dict):
        if set(actual) != set(expected):
            raise ClaimStateDiagnosticError(f"DIAGNOSTIC_FIELDS_MISMATCH:{path}")
        for key, expected_value in expected.items():
            _require_strict_match(actual[key], expected_value, f"{path}.{key}")
        return
    if isinstance(expected, list):
        if len(actual) != len(expected):
            raise ClaimStateDiagnosticError(f"DIAGNOSTIC_LENGTH_MISMATCH:{path}")
        for index, (actual_value, expected_value) in enumerate(
            zip(actual, expected, strict=True)
        ):
            _require_strict_match(actual_value, expected_value, f"{path}[{index}]")
        return
    if actual != expected:
        raise ClaimStateDiagnosticError(f"DIAGNOSTIC_VALUE_MISMATCH:{path}")


def _validate_metadata(metadata: object, label: str) -> dict[str, dict[str, object]]:
    if not isinstance(metadata, dict):
        raise ClaimStateDiagnosticError(f"{label}_METADATA_NOT_OBJECT")
    validated: dict[str, dict[str, object]] = {}
    for key, value in metadata.items():
        if not isinstance(key, str) or not key:
            raise ClaimStateDiagnosticError(f"{label}_KEY_INVALID")
        if not isinstance(value, dict) or set(value) != META_FIELDS:
            raise ClaimStateDiagnosticError(f"{label}_META_FIELDS_INVALID:{key}")
        shape = value["shape"]
        dtype = value["dtype"]
        if (
            not isinstance(shape, list)
            or any(type(dimension) is not int or dimension < 0 for dimension in shape)
            or not isinstance(dtype, str)
            or not dtype
        ):
            raise ClaimStateDiagnosticError(f"{label}_META_VALUE_INVALID:{key}")
        validated[key] = {"shape": list(shape), "dtype": dtype}
    return validated


def compare_state_dict_metadata(
    expected: object, checkpoint: object
) -> dict[str, object]:
    """Compare synthetic or derived metadata without observing tensor values."""

    expected_meta = _validate_metadata(expected, "EXPECTED")
    checkpoint_meta = _validate_metadata(checkpoint, "CHECKPOINT")
    expected_keys = set(expected_meta)
    checkpoint_keys = set(checkpoint_meta)
    missing_keys = sorted(expected_keys - checkpoint_keys)
    unexpected_keys = sorted(checkpoint_keys - expected_keys)
    mismatches = []
    for key in sorted(expected_keys & checkpoint_keys):
        expected_item = expected_meta[key]
        checkpoint_item = checkpoint_meta[key]
        if expected_item != checkpoint_item:
            mismatches.append(
                {
                    "key": key,
                    "expected_shape": expected_item["shape"],
                    "checkpoint_shape": checkpoint_item["shape"],
                    "expected_dtype": expected_item["dtype"],
                    "checkpoint_dtype": checkpoint_item["dtype"],
                }
            )
    report = {
        "schema_version": "claim_type_state_dict_diagnostic_result_v1",
        "status": "DIAGNOSTIC_COMPLETE",
        "missing_keys": missing_keys,
        "unexpected_keys": unexpected_keys,
        "shape_dtype_mismatches": mismatches,
        "counts": {
            "missing": len(missing_keys),
            "unexpected": len(unexpected_keys),
            "shape_dtype_mismatch": len(mismatches),
        },
        "tensor_values_output": False,
        "sample_accessed": False,
        "tokenizer_initialized": False,
        "cuda_initialized": False,
        "optimizer_created": False,
        "forward_executed": False,
        "backward_executed": False,
        "metrics_calculated": False,
        "checkpoint_written": False,
    }
    if set(report) != REPORT_FIELDS:
        raise AssertionError("DIAGNOSTIC_REPORT_FIELDS_INTERNAL_MISMATCH")
    return report


def _tensor_metadata(state_dict: object, label: str) -> dict[str, dict[str, object]]:
    if not isinstance(state_dict, dict):
        raise ClaimStateDiagnosticError(f"{label}_STATE_DICT_NOT_OBJECT")
    metadata: dict[str, dict[str, object]] = {}
    for key, tensor in state_dict.items():
        if (
            not isinstance(key, str)
            or not key
            or not hasattr(tensor, "shape")
            or not hasattr(tensor, "dtype")
        ):
            raise ClaimStateDiagnosticError(f"{label}_TENSOR_INVALID")
        metadata[key] = {
            "shape": [int(dimension) for dimension in tensor.shape],
            "dtype": str(tensor.dtype),
        }
    return metadata


def _load_cpu_dependencies() -> tuple[Any, Any, Any]:
    import torch
    from transformers import AutoConfig, AutoModelForSequenceClassification

    return torch, AutoConfig, AutoModelForSequenceClassification


def _validate_activation(value: dict[str, Any], proposal_sha256: str) -> None:
    expected = {
        "schema_version": "claim_type_state_dict_diagnostic_activation_v1",
        "proposal_sha256": proposal_sha256,
        "tool_sha256": _sha256(Path(__file__).read_bytes()),
        "model_lock_sha256": backend.MODEL_LOCK_SHA256,
        "device": "cpu",
        "max_attempts": 1,
        "execution_authorized": True,
    }
    try:
        _require_strict_match(value, expected)
    except ClaimStateDiagnosticError as exc:
        raise ClaimStateDiagnosticError(
            "DIAGNOSTIC_ACTIVATION_CONTENT_MISMATCH"
        ) from exc


def _is_link_or_reparse(path: Path) -> bool:
    try:
        metadata = path.lstat()
    except OSError:
        return True
    attributes = getattr(metadata, "st_file_attributes", 0)
    return path.is_symlink() or bool(
        attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def _consume_attempt_once(
    activation_sha256: str,
    proposal_sha256: str,
    state_root: Path | None = None,
) -> Path:
    """Atomically persist the sole attempt before any model bytes are read."""

    if SHA256.fullmatch(activation_sha256) is None:
        raise ClaimStateDiagnosticError("DIAGNOSTIC_ACTIVATION_SHA256_INVALID")
    if state_root is None:
        state_root = DEFAULT_ATTEMPT_STATE_ROOT
    try:
        state_root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ClaimStateDiagnosticError(
            "DIAGNOSTIC_ATTEMPT_CONSUMPTION_FAILED"
        ) from exc
    if _is_link_or_reparse(state_root) or not state_root.is_dir():
        raise ClaimStateDiagnosticError("DIAGNOSTIC_ATTEMPT_STATE_ROOT_UNSAFE")

    receipt_path = state_root / f"{activation_sha256}.consumed.json"
    receipt = {
        "schema_version": "claim_type_state_dict_diagnostic_attempt_v1",
        "status": "ATTEMPT_CONSUMED_BEFORE_MODEL_ACCESS",
        "activation_sha256": activation_sha256,
        "proposal_sha256": proposal_sha256,
        "max_attempts": 1,
    }
    payload = (json.dumps(receipt, sort_keys=True) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    try:
        descriptor = os.open(receipt_path, flags, 0o600)
    except FileExistsError as exc:
        raise ClaimStateDiagnosticError("DIAGNOSTIC_ATTEMPT_ALREADY_CONSUMED") from exc
    except OSError as exc:
        raise ClaimStateDiagnosticError(
            "DIAGNOSTIC_ATTEMPT_CONSUMPTION_FAILED"
        ) from exc
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        # A partial receipt still consumes the authorization; never remove it.
        raise
    return receipt_path


def execute_cpu_diagnostic(
    proposal_path: Path,
    activation_path: Path,
    model_root: Path,
    model_lock_path: Path,
    output_path: Path,
) -> dict[str, object]:
    """Execute only after a future, independently approved activation is frozen."""

    if FROZEN_DIAGNOSTIC_ACTIVATION_SHA256 is None:
        raise ClaimStateDiagnosticError("DIAGNOSTIC_EXECUTION_NOT_AUTHORIZED")
    if SHA256.fullmatch(FROZEN_DIAGNOSTIC_ACTIVATION_SHA256) is None:
        raise ClaimStateDiagnosticError("DIAGNOSTIC_ACTIVATION_SHA256_INVALID")

    activation = _read_exact_json(
        activation_path,
        FROZEN_DIAGNOSTIC_ACTIVATION_SHA256,
        "DIAGNOSTIC_ACTIVATION",
    )
    proposal_sha256 = activation.get("proposal_sha256")
    if not isinstance(proposal_sha256, str):
        raise ClaimStateDiagnosticError("DIAGNOSTIC_PROPOSAL_SHA256_MISSING")
    _validate_activation(activation, proposal_sha256)

    from scripts.validate_claim_type_state_dict_diagnostic_proposal import (
        validate_frozen_proposal,
    )

    proposal_receipt = validate_frozen_proposal(proposal_path)
    if proposal_receipt["sha256"] != proposal_sha256:
        raise ClaimStateDiagnosticError("DIAGNOSTIC_PROPOSAL_IDENTITY_MISMATCH")

    _consume_attempt_once(FROZEN_DIAGNOSTIC_ACTIVATION_SHA256, proposal_sha256)
    owned_model = backend._load_owned_model_bytes(model_root, model_lock_path)
    torch, auto_config, auto_model = _load_cpu_dependencies()
    try:
        config_payload = json.loads(owned_model.files["config.json"].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError) as exc:
        raise ClaimStateDiagnosticError("DIAGNOSTIC_CONFIG_INVALID") from exc
    if not isinstance(config_payload, dict):
        raise ClaimStateDiagnosticError("DIAGNOSTIC_CONFIG_INVALID")
    model_type = config_payload.pop("model_type", None)
    if model_type != "bert":
        raise ClaimStateDiagnosticError("DIAGNOSTIC_MODEL_TYPE_INVALID")
    config = auto_config.for_model(model_type, **config_payload)
    config.num_labels = len(backend.LABELS)
    config.id2label = {index: label for index, label in enumerate(backend.LABELS)}
    config.label2id = {label: index for index, label in enumerate(backend.LABELS)}
    config.problem_type = "multi_label_classification"
    model = auto_model.from_config(config)
    try:
        checkpoint = torch.load(
            io.BytesIO(owned_model.files["pytorch_model.bin"]),
            map_location="cpu",
            weights_only=True,
        )
    except Exception as exc:
        raise ClaimStateDiagnosticError("DIAGNOSTIC_WEIGHTS_INVALID") from exc
    report = compare_state_dict_metadata(
        _tensor_metadata(model.state_dict(), "EXPECTED"),
        _tensor_metadata(checkpoint, "CHECKPOINT"),
    )
    payload = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proposal", type=Path)
    parser.add_argument("activation", type=Path)
    parser.add_argument("model_root", type=Path)
    parser.add_argument("model_lock", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = execute_cpu_diagnostic(
        args.proposal,
        args.activation,
        args.model_root,
        args.model_lock,
        args.output,
    )
    print(json.dumps(report, sort_keys=True))


__all__ = [
    "DEFAULT_ATTEMPT_STATE_ROOT",
    "FROZEN_DIAGNOSTIC_ACTIVATION_SHA256",
    "ClaimStateDiagnosticError",
    "compare_state_dict_metadata",
    "execute_cpu_diagnostic",
]


if __name__ == "__main__":
    main()
