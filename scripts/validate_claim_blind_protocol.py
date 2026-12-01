"""Fail closed if the developer-facing blind-test contract drifts or leaks material."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

CANONICAL_LABELS = ["efficacy", "absolute", "time_bound", "medical", "endorsement"]
EXPECTED_PROTOCOL: dict[str, Any] = {
    "schema_version": "claim_type_blind_test_protocol_v1",
    "status": "AWAITING_NON_DEVELOPER_BLIND_SET",
    "canonical_labels": CANONICAL_LABELS,
    "minimum_sample_count": 30,
    "author_role": "non_training_developer",
    "answer_key_custodian_role": "independent_reviewer",
    "training_developer_must_not_receive_before_model_freeze": [
        "blind_input_text",
        "answer_key",
        "label_distribution",
        "template_recipe",
    ],
    "required_pre_evaluation_freeze": [
        "code_sha",
        "model_sha256",
        "training_data_sha256",
        "thresholds_sha256",
        "prediction_command_sha256",
    ],
    "release_sequence": [
        "freeze_model_and_thresholds",
        "custodian_releases_inputs_without_answers",
        "developer_returns_predictions",
        "custodian_scores_once",
        "custodian_releases_audit_report",
    ],
    "forbidden_uses": [
        "training",
        "threshold_selection",
        "hyperparameter_tuning",
        "early_stopping",
        "prompt_revision",
    ],
    "formal_metric_status": "blocked_until_independent_protocol_and_labels_are_approved",
}
EXPECTED_REQUEST: dict[str, Any] = {
    "schema_version": "claim_type_blind_test_request_v1",
    "status": "REQUEST_NON_DEVELOPER_CREATION_AND_CUSTODY",
    "requested_by_role": "training_developer",
    "requested_sample_count": 30,
    "canonical_labels": CANONICAL_LABELS,
    "must_be_novel_against": [
        "claim_type_development_pipeline_smoke_2026-09-15_v3",
        "shared_six_slot_claim_recipe_v1",
    ],
    "developer_visible_payload_now": False,
    "developer_visible_labels_before_scoring": False,
    "input_release_condition": "model_code_training_data_and_thresholds_frozen",
    "answer_key_release_condition": "predictions_returned_and_scored_once",
    "custody": "independent_reviewer_private_storage_outside_git_and_training_logs",
    "notes": "Do not return blind text, labels, distribution, or generation recipe during v3 development-set review. Return only protocol verdict and a blinded set identifier/hash commitment.",
}
SENSITIVE_KEYS = {
    "text",
    "texts",
    "content",
    "contents",
    "label",
    "labels",
    "answer",
    "answers",
    "answer_key",
    "label_distribution",
    "template_recipe",
    "generation_recipe",
    "blind_input_text",
    "blind_text",
}


def _material_paths(value: Any, path: tuple[str, ...] = ()) -> list[str]:
    findings: list[str] = []
    if isinstance(value, Mapping):
        for key, child in value.items():
            if not isinstance(key, str):
                findings.append(".".join((*path, "<non-string-key>")))
                continue
            child_path = (*path, key)
            if key.casefold() in SENSITIVE_KEYS and child_path != ("canonical_labels",):
                findings.append(".".join(child_path))
            findings.extend(_material_paths(child, child_path))
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        for index, child in enumerate(value):
            findings.extend(_material_paths(child, (*path, str(index))))
    return findings


def _require_exact(name: str, actual: Any, expected: dict[str, Any]) -> None:
    if not isinstance(actual, dict):
        raise TypeError(f"BLIND_{name}_NOT_OBJECT")
    unknown = sorted(set(actual) - set(expected))
    missing = sorted(set(expected) - set(actual))
    if unknown:
        raise ValueError(f"BLIND_{name}_UNKNOWN_FIELDS:{','.join(unknown)}")
    if missing:
        raise ValueError(f"BLIND_{name}_MISSING_FIELDS:{','.join(missing)}")
    for key, expected_value in expected.items():
        if (
            type(actual[key]) is not type(expected_value)
            or actual[key] != expected_value
        ):
            raise ValueError(f"BLIND_{name}_CONTRACT_CHANGED:{key}")


def validate(protocol: dict[str, Any], request: dict[str, Any]) -> dict[str, object]:
    findings = [f"protocol.{path}" for path in _material_paths(protocol)]
    findings.extend(f"request.{path}" for path in _material_paths(request))
    if findings:
        raise ValueError(f"BLIND_MATERIAL_EXPOSED_TO_DEVELOPER:{','.join(findings)}")
    _require_exact("PROTOCOL", protocol, EXPECTED_PROTOCOL)
    _require_exact("REQUEST", request, EXPECTED_REQUEST)
    return {
        "status": "passed",
        "blind_material_present": bool(findings),
        "answer_key_present": any("answer" in path for path in findings),
        "training_authorized": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--request", type=Path, required=True)
    args = parser.parse_args()
    result = validate(
        json.loads(args.protocol.read_text("utf-8")),
        json.loads(args.request.read_text("utf-8")),
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
