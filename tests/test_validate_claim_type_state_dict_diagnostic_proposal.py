"""Strict proposal checks without reading the real model root."""

import hashlib
import json
from copy import deepcopy

import pytest

import scripts.validate_claim_type_state_dict_diagnostic_proposal as validator
from scripts.validate_claim_type_state_dict_diagnostic_proposal import (
    DiagnosticProposalError,
)


def encode(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def test_exact_proposal_binds_tool_lock_and_ten_members() -> None:
    result = validator.validate()
    assert result == {
        "status": "VALID_DIAGNOSTIC_PROPOSAL_NOT_AUTHORIZED",
        "sha256": validator.PROPOSAL_SHA256,
        "size_bytes": 2980,
        "tool_sha256": "02eec121d484f75c6b52fc7cbb60e13ab957cbf06ae28daa11e1f5d2b09ceae1",
        "model_lock_sha256": "22054c7b26b51cf5132243dfbcee162b77c165c7504aa223bc80239b103d8c9c",
        "model_member_count": 10,
        "device": "cpu",
        "execution_authorized": False,
        "actual_model_access_performed": False,
    }


@pytest.mark.parametrize(
    "mutation",
    [
        lambda value: value.update(extra=True),
        lambda value: value.update(status="APPROVED"),
        lambda value: value.update(execution_authorized=True),
        lambda value: value.update(activation_sha256="0" * 64),
        lambda value: value["runtime"].update(device="cuda"),
        lambda value: value["runtime"].update(max_attempts=2),
        lambda value: value["runtime"].update(sample_access_allowed=True),
        lambda value: value["runtime"].update(tokenizer_initialization_allowed=True),
        lambda value: value["runtime"].update(optimizer_creation_allowed=True),
        lambda value: value["runtime"].update(forward_allowed=True),
        lambda value: value["runtime"].update(metrics_allowed=True),
        lambda value: value["tool"].update(sha256="0" * 64),
        lambda value: value["model"]["members"].pop(),
        lambda value: value["forbidden_outputs"].remove("tensor_values"),
    ],
)
def test_scope_mutations_fail_even_with_recomputed_outer_hash(mutation) -> None:
    value = deepcopy(validator.expected_proposal())
    mutation(value)
    payload = encode(value)
    with pytest.raises(DiagnosticProposalError, match="MISMATCH"):
        validator._validate_payload(payload, hashlib.sha256(payload).hexdigest())


@pytest.mark.parametrize(
    ("path", "replacement"),
    [
        (("runtime", "max_attempts"), True),
        (("execution_authorized",), 0),
        (("real_model_access_performed",), 0),
        (("synthetic_tests_only",), 1),
        (("tool", "bytes"), 14649.0),
    ],
)
def test_recursive_type_drift_fails_closed(path, replacement) -> None:
    value = deepcopy(validator.expected_proposal())
    target = value
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = replacement
    payload = encode(value)
    with pytest.raises(DiagnosticProposalError, match="TYPE_MISMATCH"):
        validator._validate_payload(payload, hashlib.sha256(payload).hexdigest())


def test_duplicate_hash_and_line_ending_drift_fail_closed() -> None:
    duplicate = b'{"task_id":"a","task_id":"b"}\n'
    with pytest.raises(DiagnosticProposalError, match="DUPLICATE_FIELD"):
        validator._validate_payload(duplicate, hashlib.sha256(duplicate).hexdigest())
    payload = validator.DEFAULT_PROPOSAL.read_bytes()
    with pytest.raises(DiagnosticProposalError, match="SHA256_MISMATCH"):
        validator._validate_payload(payload + b"\n", validator.PROPOSAL_SHA256)
    crlf = payload.replace(b"\n", b"\r\n")
    with pytest.raises(DiagnosticProposalError, match="NOT_UTF8_LF"):
        validator._validate_payload(crlf, hashlib.sha256(crlf).hexdigest())


def test_diagnostic_execution_remains_not_activated() -> None:
    assert validator.diagnostic.FROZEN_DIAGNOSTIC_ACTIVATION_SHA256 is None


def test_frozen_content_validation_is_independent_of_activation(monkeypatch) -> None:
    monkeypatch.setattr(
        validator.diagnostic, "FROZEN_DIAGNOSTIC_ACTIVATION_SHA256", "0" * 64
    )
    assert validator.validate_frozen_proposal()["sha256"] == validator.PROPOSAL_SHA256
    with pytest.raises(DiagnosticProposalError, match="ALREADY_ACTIVATED"):
        validator.validate()
