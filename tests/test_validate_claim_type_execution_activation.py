"""Final activation byte checks; the production freeze remains disabled."""

import hashlib
import json
from copy import deepcopy

import pytest

import scripts.validate_claim_type_execution_activation as activation
from scripts.validate_claim_type_execution_activation import FinalActivationError


def encode(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def test_exact_final_activation_bytes_match_before_freeze_check(monkeypatch) -> None:
    monkeypatch.setattr(activation.backend, "FROZEN_ACTIVATION_SHA256", None)
    assert activation.validate() == {
        "status": "VALID_FINAL_ACTIVATION_NOT_FROZEN",
        "sha256": activation.ACTIVATION_SHA256,
        "size_bytes": 1680,
        "execution_activation_review_sha": activation.EXECUTION_ACTIVATION_REVIEW_SHA,
        "candidate_execution_authorized": True,
        "production_execution_authorized": False,
        "actual_execution_performed": False,
    }
    assert activation.backend.FROZEN_ACTIVATION_SHA256 is None


@pytest.mark.parametrize(
    "mutation",
    [
        lambda value: value.update(extra=True),
        lambda value: value.pop("runtime"),
        lambda value: value.update(backend_product_sha="0" * 40),
        lambda value: value.update(backend_review_sha="0" * 40),
        lambda value: value.update(execution_activation_review_sha="0" * 40),
        lambda value: value["data"].update(sha256="0" * 64),
        lambda value: value["model"].update(revision="main"),
        lambda value: value["selected_samples"].reverse(),
        lambda value: value["runtime"].update(optimizer_steps=2),
        lambda value: value["runtime"].update(formal_metrics_enabled=True),
        lambda value: value["runtime"].update(checkpoint_publication_enabled=True),
        lambda value: value.update(execution_authorized=False),
    ],
)
def test_scope_mutations_fail_with_recomputed_outer_hash(mutation) -> None:
    value = deepcopy(activation.expected_activation())
    mutation(value)
    payload = encode(value)
    with pytest.raises(FinalActivationError, match="SCOPE_MISMATCH"):
        activation._validate_payload(payload, hashlib.sha256(payload).hexdigest())


@pytest.mark.parametrize(
    ("path", "replacement"),
    [
        (("runtime", "optimizer_steps"), True),
        (("runtime", "seed"), 20260915.0),
        (("runtime", "max_length"), 128.0),
        (("runtime", "formal_metrics_enabled"), 0),
        (("runtime", "checkpoint_publication_enabled"), 0),
        (("execution_authorized",), 1),
    ],
)
def test_recursive_type_drifts_fail_closed(path, replacement) -> None:
    value = deepcopy(activation.expected_activation())
    target = value
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = replacement
    payload = encode(value)
    with pytest.raises(FinalActivationError, match="SCOPE_MISMATCH:TYPE"):
        activation._validate_payload(payload, hashlib.sha256(payload).hexdigest())


def test_duplicate_field_byte_and_line_ending_drift_fail() -> None:
    duplicate = b'{"task_id":"B-TRAIN-60","task_id":"B-TRAIN-60"}\n'
    with pytest.raises(FinalActivationError, match="DUPLICATE_FIELD"):
        activation._validate_payload(duplicate, hashlib.sha256(duplicate).hexdigest())
    payload = activation.DEFAULT_ACTIVATION.read_bytes()
    with pytest.raises(FinalActivationError, match="SHA256_MISMATCH"):
        activation._validate_payload(payload + b"\n", activation.ACTIVATION_SHA256)
    crlf = payload.replace(b"\n", b"\r\n")
    with pytest.raises(FinalActivationError, match="NOT_UTF8_LF"):
        activation._validate_payload(crlf, hashlib.sha256(crlf).hexdigest())


def test_validator_reports_consumed_production_activation_revoked() -> None:
    assert activation.backend.FROZEN_ACTIVATION_SHA256 is None
    result = activation.validate()
    assert result["status"] == "VALID_FINAL_ACTIVATION_NOT_FROZEN"
    assert result["production_execution_authorized"] is False
    assert result["actual_execution_performed"] is False
