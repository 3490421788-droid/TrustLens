"""Validate the frozen CPU-only state-dict diagnostic proposal."""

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

diagnostic = importlib.import_module("scripts.diagnose_claim_type_model_state")

DEFAULT_PROPOSAL = (
    PROJECT_ROOT
    / "configs/experiments/claim_type_state_dict_cpu_diagnostic.proposal.json"
)
PROPOSAL_SHA256 = "0a22d417be3ed6b24c6e77a9ab4109a8e6aa32a9d1a8027d99c96f7c9f0b6b0b"


class DiagnosticProposalError(RuntimeError):
    """Fail-closed proposal validation error."""


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _is_link_or_reparse(path: Path) -> bool:
    try:
        metadata = path.lstat()
    except OSError:
        return True
    attributes = getattr(metadata, "st_file_attributes", 0)
    return path.is_symlink() or bool(
        attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise DiagnosticProposalError("DIAGNOSTIC_PROPOSAL_DUPLICATE_FIELD")
        value[key] = item
    return value


def _require_strict_match(actual: object, expected: object, path: str = "$") -> None:
    if type(actual) is not type(expected):
        raise DiagnosticProposalError(f"DIAGNOSTIC_PROPOSAL_TYPE_MISMATCH:{path}")
    if isinstance(expected, dict):
        if set(actual) != set(expected):
            raise DiagnosticProposalError(f"DIAGNOSTIC_PROPOSAL_FIELDS_MISMATCH:{path}")
        for key, expected_value in expected.items():
            _require_strict_match(actual[key], expected_value, f"{path}.{key}")
        return
    if isinstance(expected, list):
        if len(actual) != len(expected):
            raise DiagnosticProposalError(f"DIAGNOSTIC_PROPOSAL_LENGTH_MISMATCH:{path}")
        for index, (actual_value, expected_value) in enumerate(
            zip(actual, expected, strict=True)
        ):
            _require_strict_match(actual_value, expected_value, f"{path}[{index}]")
        return
    if actual != expected:
        raise DiagnosticProposalError(f"DIAGNOSTIC_PROPOSAL_VALUE_MISMATCH:{path}")


def _decode(payload: bytes, label: str) -> dict[str, Any]:
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DiagnosticProposalError(f"{label}_NOT_UTF8") from exc
    if "\r" in text or not text.endswith("\n"):
        raise DiagnosticProposalError(f"{label}_NOT_UTF8_LF")
    try:
        value = json.loads(text, object_pairs_hook=_unique_object)
    except json.JSONDecodeError as exc:
        raise DiagnosticProposalError(f"{label}_INVALID_JSON") from exc
    if not isinstance(value, dict):
        raise DiagnosticProposalError(f"{label}_NOT_OBJECT")
    return value


def expected_proposal() -> dict[str, Any]:
    payload = DEFAULT_PROPOSAL.read_bytes()
    if _sha256(payload) != PROPOSAL_SHA256:
        raise DiagnosticProposalError("DEFAULT_DIAGNOSTIC_PROPOSAL_SHA256_MISMATCH")
    return _decode(payload, "DEFAULT_DIAGNOSTIC_PROPOSAL")


def _validate_payload(payload: bytes, expected_sha256: str) -> dict[str, Any]:
    if _sha256(payload) != expected_sha256:
        raise DiagnosticProposalError("DIAGNOSTIC_PROPOSAL_SHA256_MISMATCH")
    value = _decode(payload, "DIAGNOSTIC_PROPOSAL")
    _require_strict_match(value, expected_proposal())
    return value


def _read_regular(path: Path, label: str) -> bytes:
    if _is_link_or_reparse(path) or not path.is_file():
        raise DiagnosticProposalError(f"{label}_NOT_REGULAR_FILE")
    return path.read_bytes()


def _normalize_members(lock: dict[str, Any]) -> list[dict[str, object]]:
    rows = [*lock.get("files", []), *lock.get("source_evidence", [])]
    members = []
    for row in rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("path"), str)
            or not isinstance(row.get("bytes"), int)
            or not isinstance(row.get("sha256"), str)
        ):
            raise DiagnosticProposalError("DIAGNOSTIC_MODEL_MEMBER_INVALID")
        members.append(
            {"path": row["path"], "bytes": row["bytes"], "sha256": row["sha256"]}
        )
    members.sort(key=lambda item: item["path"])
    if len(members) != 10 or len({item["path"] for item in members}) != 10:
        raise DiagnosticProposalError("DIAGNOSTIC_MODEL_MEMBER_SET_INVALID")
    return members


def validate_frozen_proposal(path: Path = DEFAULT_PROPOSAL) -> dict[str, object]:
    """Validate frozen proposal content independently of activation state."""

    proposal_payload = _read_regular(path, "DIAGNOSTIC_PROPOSAL")
    value = _validate_payload(proposal_payload, PROPOSAL_SHA256)

    tool_path = (PROJECT_ROOT / value["tool"]["path"]).resolve()
    if not tool_path.is_relative_to(PROJECT_ROOT):
        raise DiagnosticProposalError("DIAGNOSTIC_TOOL_PATH_ESCAPED")
    tool_payload = _read_regular(tool_path, "DIAGNOSTIC_TOOL")
    if (
        len(tool_payload) != value["tool"]["bytes"]
        or _sha256(tool_payload) != value["tool"]["sha256"]
    ):
        raise DiagnosticProposalError("DIAGNOSTIC_TOOL_IDENTITY_MISMATCH")

    lock_path = (PROJECT_ROOT / value["model"]["lock_path"]).resolve()
    if not lock_path.is_relative_to(PROJECT_ROOT):
        raise DiagnosticProposalError("DIAGNOSTIC_MODEL_LOCK_PATH_ESCAPED")
    lock_payload = _read_regular(lock_path, "DIAGNOSTIC_MODEL_LOCK")
    if (
        len(lock_payload) != value["model"]["lock_bytes"]
        or _sha256(lock_payload) != value["model"]["lock_sha256"]
    ):
        raise DiagnosticProposalError("DIAGNOSTIC_MODEL_LOCK_IDENTITY_MISMATCH")
    lock = _decode(lock_payload, "DIAGNOSTIC_MODEL_LOCK")
    if value["model"]["members"] != _normalize_members(lock):
        raise DiagnosticProposalError("DIAGNOSTIC_MODEL_MEMBER_IDENTITY_MISMATCH")
    if value["model"]["revision"] != lock.get("model_revision"):
        raise DiagnosticProposalError("DIAGNOSTIC_MODEL_REVISION_MISMATCH")
    if value["model"]["name"] != lock.get("name"):
        raise DiagnosticProposalError("DIAGNOSTIC_MODEL_NAME_MISMATCH")
    return {
        "status": "VALID_DIAGNOSTIC_PROPOSAL_NOT_AUTHORIZED",
        "sha256": _sha256(proposal_payload),
        "size_bytes": len(proposal_payload),
        "tool_sha256": value["tool"]["sha256"],
        "model_lock_sha256": value["model"]["lock_sha256"],
        "model_member_count": len(value["model"]["members"]),
        "device": value["runtime"]["device"],
        "execution_authorized": False,
        "actual_model_access_performed": False,
    }


def validate(path: Path = DEFAULT_PROPOSAL) -> dict[str, object]:
    """Validate the proposal-stage product, which must remain unactivated."""

    receipt = validate_frozen_proposal(path)
    if diagnostic.FROZEN_DIAGNOSTIC_ACTIVATION_SHA256 is not None:
        raise DiagnosticProposalError("DIAGNOSTIC_EXECUTION_ALREADY_ACTIVATED")
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proposal", nargs="?", type=Path, default=DEFAULT_PROPOSAL)
    args = parser.parse_args()
    print(json.dumps(validate(args.proposal), sort_keys=True))


if __name__ == "__main__":
    main()
