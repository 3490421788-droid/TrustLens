"""The diagnostic activation proposal is strict and never activates execution."""

import hashlib
import json
from copy import deepcopy

import pytest

import scripts.validate_claim_type_state_dict_diagnostic_activation_proposal as proposal
from scripts.validate_claim_type_state_dict_diagnostic_activation_proposal import (
    DiagnosticActivationProposalError,
)


def encode(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def test_exact_proposal_is_valid_but_not_activated(monkeypatch) -> None:
    monkeypatch.setattr(
        proposal.activation_state, "FROZEN_DIAGNOSTIC_ACTIVATION_SHA256", None
    )
    result = proposal.validate()
    assert result == {
        "status": "VALID_DIAGNOSTIC_ACTIVATION_PROPOSAL_NOT_ACTIVATED",
        "sha256": proposal.PROPOSAL_SHA256,
        "size_bytes": 2456,
        "diagnostic_product_sha": proposal.DIAGNOSTIC_PRODUCT_SHA,
        "diagnostic_review_sha": proposal.DIAGNOSTIC_REVIEW_SHA,
        "production_execution_authorized": False,
        "actual_execution_performed": False,
    }


@pytest.mark.parametrize(
    "mutation",
    [
        lambda value: value.update(extra=True),
        lambda value: value.pop("guardrails"),
        lambda value: value.update(status="APPROVED_RESTRICTED_EXECUTION"),
        lambda value: value.update(diagnostic_product_sha="0" * 40),
        lambda value: value.update(diagnostic_review_sha="0" * 40),
        lambda value: value["diagnostic_request"].update(proposal_sha256="0" * 64),
        lambda value: value["diagnostic_request"].update(tool_sha256="0" * 64),
        lambda value: value["diagnostic_request"].update(
            activation_freeze_module_sha256="0" * 64
        ),
        lambda value: value["diagnostic_request"].update(model_member_count=9),
        lambda value: value["runtime"].update(device="cuda"),
        lambda value: value["runtime"].update(max_attempts=2),
        lambda value: value["runtime"].update(sample_access_allowed=True),
        lambda value: value["runtime"].update(tokenizer_initialization_allowed=True),
        lambda value: value["runtime"].update(optimizer_creation_allowed=True),
        lambda value: value["runtime"].update(forward_allowed=True),
        lambda value: value["runtime"].update(metrics_allowed=True),
        lambda value: value["requested_activation"].update(device="cuda"),
        lambda value: value["requested_activation"].update(max_attempts=2),
        lambda value: value["requested_activation"].update(execution_authorized=False),
        lambda value: value["production_state"].update(activation_file_exists=True),
        lambda value: value["production_state"].update(
            frozen_activation_sha256="0" * 64
        ),
        lambda value: value["production_state"].update(execution_authorized=True),
        lambda value: value["production_state"].update(attempt_consumed=True),
        lambda value: value["guardrails"].update(real_model_access_performed=True),
        lambda value: value["guardrails"].update(forward_executed=True),
        lambda value: value["guardrails"].update(second_smoke_executed=True),
        lambda value: value["guardrails"].update(training_started=True),
    ],
)
def test_scope_mutations_fail_with_recomputed_outer_hash(mutation) -> None:
    value = deepcopy(proposal.expected_proposal())
    mutation(value)
    payload = encode(value)
    with pytest.raises(DiagnosticActivationProposalError, match="SCOPE_MISMATCH"):
        proposal._validate_payload(payload, hashlib.sha256(payload).hexdigest())


@pytest.mark.parametrize(
    ("path", "replacement"),
    [
        (("diagnostic_request", "model_member_count"), 10.0),
        (("runtime", "max_attempts"), True),
        (("runtime", "max_attempts"), 1.0),
        (("runtime", "sample_access_allowed"), 0),
        (("requested_activation", "max_attempts"), True),
        (("requested_activation", "execution_authorized"), 1),
        (("production_state", "activation_file_exists"), 0),
        (("production_state", "execution_authorized"), 0),
        (("production_state", "attempt_consumed"), 0),
        (("guardrails", "real_model_access_performed"), 0),
        (("guardrails", "training_started"), 0),
    ],
)
def test_recursive_bool_int_float_type_drift_fails(path, replacement) -> None:
    value = deepcopy(proposal.expected_proposal())
    target = value
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = replacement
    payload = encode(value)
    with pytest.raises(DiagnosticActivationProposalError, match="TYPE"):
        proposal._validate_payload(payload, hashlib.sha256(payload).hexdigest())


def test_duplicate_byte_and_line_ending_drift_fail_closed() -> None:
    duplicate = b'{"task_id":"a","task_id":"b"}\n'
    with pytest.raises(DiagnosticActivationProposalError, match="DUPLICATE_FIELD"):
        proposal._validate_payload(duplicate, hashlib.sha256(duplicate).hexdigest())
    payload = proposal.DEFAULT_PROPOSAL.read_bytes()
    with pytest.raises(DiagnosticActivationProposalError, match="SHA256_MISMATCH"):
        proposal._validate_payload(payload + b"\n", proposal.PROPOSAL_SHA256)
    crlf = payload.replace(b"\n", b"\r\n")
    with pytest.raises(DiagnosticActivationProposalError, match="NOT_UTF8_LF"):
        proposal._validate_payload(crlf, hashlib.sha256(crlf).hexdigest())


def test_existing_production_freeze_is_rejected(monkeypatch) -> None:
    monkeypatch.setattr(
        proposal.activation_state,
        "FROZEN_DIAGNOSTIC_ACTIVATION_SHA256",
        "0" * 64,
    )
    with pytest.raises(DiagnosticActivationProposalError, match="ALREADY_FROZEN"):
        proposal._validate_payload(
            proposal.DEFAULT_PROPOSAL.read_bytes(), proposal.PROPOSAL_SHA256
        )
