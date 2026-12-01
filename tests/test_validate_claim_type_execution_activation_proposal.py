"""Execution activation proposal validation tests; never execute the backend."""

import hashlib
import json
from copy import deepcopy

import pytest

import scripts.validate_claim_type_execution_activation_proposal as proposal
from scripts.validate_claim_type_execution_activation_proposal import (
    ActivationProposalError,
)


def encode(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def test_exact_proposal_bytes_match_before_freeze_check(monkeypatch) -> None:
    monkeypatch.setattr(proposal.backend, "FROZEN_ACTIVATION_SHA256", None)
    result = proposal.validate()
    assert result == {
        "status": "VALID_PROPOSAL_NOT_ACTIVATED",
        "sha256": proposal.PROPOSAL_SHA256,
        "size_bytes": 2155,
        "backend_product_sha": proposal.BACKEND_PRODUCT_SHA,
        "backend_review_sha": proposal.BACKEND_REVIEW_SHA,
        "production_execution_authorized": False,
        "actual_execution_performed": False,
    }
    assert proposal.backend.FROZEN_ACTIVATION_SHA256 is None


@pytest.mark.parametrize(
    "mutation",
    [
        lambda value: value.update(extra=True),
        lambda value: value.pop("guardrails"),
        lambda value: value.update(status="APPROVED_RESTRICTED_EXECUTION"),
        lambda value: value.update(backend_product_sha="0" * 40),
        lambda value: value.update(backend_review_sha="0" * 40),
        lambda value: value["request"].update(proposal_sha256="0" * 64),
        lambda value: value["data"].update(sha256="0" * 64),
        lambda value: value["model"].update(revision="main"),
        lambda value: value["selected_samples"].reverse(),
        lambda value: value["runtime"].update(optimizer_steps=2),
        lambda value: value["runtime"].update(formal_metrics_enabled=True),
        lambda value: value["runtime"].update(checkpoint_publication_enabled=True),
        lambda value: value["requested_activation"].update(
            execution_activation_review_sha="0" * 40
        ),
        lambda value: value["production_state"].update(execution_authorized=True),
        lambda value: value["production_state"].update(
            frozen_activation_sha256="0" * 64
        ),
        lambda value: value["guardrails"].update(actual_execution_performed=True),
        lambda value: value["guardrails"].update(training_started=True),
        lambda value: value["guardrails"].update(formal_metrics_computed=True),
        lambda value: value["guardrails"].update(checkpoint_written=True),
        lambda value: value["guardrails"].update(blind_test_material_accessed=True),
    ],
)
def test_scope_mutations_fail_even_with_matching_outer_hash(mutation) -> None:
    value = deepcopy(proposal.expected_proposal())
    mutation(value)
    payload = encode(value)
    with pytest.raises(ActivationProposalError, match="SCOPE_MISMATCH"):
        proposal._validate_payload(payload, hashlib.sha256(payload).hexdigest())


@pytest.mark.parametrize(
    ("path", "replacement"),
    [
        (("runtime", "optimizer_steps"), True),
        (("runtime", "seed"), 20260915.0),
        (("runtime", "max_length"), 128.0),
        (("runtime", "formal_metrics_enabled"), 0),
        (("runtime", "checkpoint_publication_enabled"), 0),
        (("requested_activation", "execution_authorized"), 1),
        (("production_state", "execution_authorized"), 0),
        (("guardrails", "actual_execution_performed"), 0),
        (("guardrails", "training_started"), 0),
        (("guardrails", "formal_metrics_computed"), 0),
        (("guardrails", "checkpoint_written"), 0),
        (("guardrails", "blind_test_material_accessed"), 0),
    ],
)
def test_recursive_bool_int_and_int_float_type_drifts_fail_closed(
    path, replacement
) -> None:
    value = deepcopy(proposal.expected_proposal())
    target = value
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = replacement
    payload = encode(value)
    with pytest.raises(ActivationProposalError, match="SCOPE_MISMATCH:TYPE"):
        proposal._validate_payload(payload, hashlib.sha256(payload).hexdigest())


def test_duplicate_json_field_fails_closed() -> None:
    payload = b'{"task_id":"B-TRAIN-60","task_id":"B-TRAIN-60"}\n'
    with pytest.raises(ActivationProposalError, match="DUPLICATE_FIELD"):
        proposal._validate_payload(payload, hashlib.sha256(payload).hexdigest())


def test_byte_drift_and_line_ending_drift_fail() -> None:
    payload = proposal.DEFAULT_PROPOSAL.read_bytes()
    with pytest.raises(ActivationProposalError, match="SHA256_MISMATCH"):
        proposal._validate_payload(payload + b"\n", proposal.PROPOSAL_SHA256)
    crlf = payload.replace(b"\n", b"\r\n")
    with pytest.raises(ActivationProposalError, match="NOT_UTF8_LF"):
        proposal._validate_payload(crlf, hashlib.sha256(crlf).hexdigest())


def test_validator_reports_consumed_production_activation_revoked() -> None:
    assert proposal.backend.FROZEN_ACTIVATION_SHA256 is None
    result = proposal.validate()
    assert result["status"] == "VALID_PROPOSAL_NOT_ACTIVATED"
    assert result["production_execution_authorized"] is False
    assert result["actual_execution_performed"] is False
