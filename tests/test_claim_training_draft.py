"""Annotation proposals never constitute training approval."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from scripts.prepare_claim_training_draft import LABELS, rows
from scripts.validate_claim_blind_protocol import validate


def test_sixty_grouped_unapproved_drafts() -> None:
    drafts = rows()
    assert len(drafts) == 60
    assert len({row["sample_id"] for row in drafts}) == 60
    assert len({row["text_sha256"] for row in drafts}) == 60
    groups = {}
    for row in drafts:
        groups.setdefault(row["group_id"], set()).add(row["development_partition"])
        assert (
            row["text_sha256"]
            == hashlib.sha256(row["text"].encode("utf-8")).hexdigest()
        )
        assert row["target"] == {"start": 0, "end": len(row["text"])}
        assert set(row["proposed_labels"]) <= set(LABELS)
        assert "time_promise" not in row["proposed_labels"]
        assert row["approved_labels"] is None
        assert row["training_authorized"] is False
        assert row["split_frozen"] is False
        assert row["review_status"] == "draft"
        assert row["factual_truth_label"] is None
        assert row["dataset_role"] == "development_pipeline_smoke"
        assert row["split_proposal"] is None
        assert row["license_or_permission"]["public_redistribution"] is False
        assert (
            "internal_supervised_training_pipeline_smoke_after_independent_approval"
            in row["license_or_permission"]["allowed_uses"]
        )
    assert len(groups) == 10
    assert all(len(splits) == 1 for splits in groups.values())


def test_training_configuration_remains_disabled() -> None:
    config = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "configs/experiments/claim_type_first_train.draft.json"
        ).read_text(encoding="utf-8")
    )
    assert config["training_enabled"] is False
    assert config["formal_metrics_enabled"] is False
    assert config["data_sha256"] is None
    assert config["annotation_review_sha"] is None
    assert config["training_scope_review_sha"] is None
    assert config["model_revision"] is None
    assert config["labels"] == list(LABELS)
    assert config["dataset_role"] == "development_pipeline_smoke"
    assert config["independent_test_dataset"] is None
    assert config["threshold_selection_enabled"] is False


def test_blind_protocol_keeps_inputs_and_answers_from_developer() -> None:
    protocol = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "configs/experiments/claim_type_blind_test_protocol_v1.json"
        ).read_text(encoding="utf-8")
    )
    request = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "configs/experiments/claim_type_blind_test_request_v1.json"
        ).read_text(encoding="utf-8")
    )
    assert protocol["canonical_labels"] == request["canonical_labels"] == list(LABELS)
    assert protocol["status"] == "AWAITING_NON_DEVELOPER_BLIND_SET"
    assert request["developer_visible_payload_now"] is False
    assert request["developer_visible_labels_before_scoring"] is False
    assert set(protocol["forbidden_uses"]) >= {"training", "threshold_selection"}
    assert validate(protocol, request)["status"] == "passed"


def blind_contracts() -> tuple[dict[str, object], dict[str, object]]:
    root = Path(__file__).resolve().parents[1] / "configs/experiments"
    return (
        json.loads(
            (root / "claim_type_blind_test_protocol_v1.json").read_text("utf-8")
        ),
        json.loads((root / "claim_type_blind_test_request_v1.json").read_text("utf-8")),
    )


def test_nested_blind_material_rejected() -> None:
    protocol, request = blind_contracts()
    request["payload"] = {"nested": {"text": "secret", "labels": ["medical"]}}
    with pytest.raises(ValueError, match="BLIND_MATERIAL_EXPOSED"):
        validate(protocol, request)


@pytest.mark.parametrize(
    ("target", "key", "value", "error"),
    [
        ("request", "template_recipe", "secret", "MATERIAL_EXPOSED"),
        (
            "request",
            "input_release_condition",
            "release_immediately",
            "CONTRACT_CHANGED",
        ),
        ("protocol", "required_pre_evaluation_freeze", [], "CONTRACT_CHANGED"),
        ("protocol", "release_sequence", [], "CONTRACT_CHANGED"),
        (
            "protocol",
            "forbidden_uses",
            ["training", "threshold_selection", "hyperparameter_tuning"],
            "CONTRACT_CHANGED",
        ),
    ],
)
def test_a_negative_probes_rejected(
    target: str, key: str, value: object, error: str
) -> None:
    protocol, request = blind_contracts()
    selected = protocol if target == "protocol" else request
    selected[key] = value
    with pytest.raises(ValueError, match=error):
        validate(protocol, request)


def test_unknown_nested_and_missing_contract_rejected() -> None:
    protocol, request = blind_contracts()
    request["metadata"] = {"innocent": True}
    with pytest.raises(ValueError, match="UNKNOWN_FIELDS"):
        validate(protocol, request)
    protocol, request = blind_contracts()
    del protocol["release_sequence"]
    with pytest.raises(ValueError, match="MISSING_FIELDS"):
        validate(protocol, request)


def test_recursive_answer_alias_rejected() -> None:
    protocol, request = blind_contracts()
    mutated = deepcopy(request)
    mutated["metadata"] = [{"answer_key": {"id": ["efficacy"]}}]
    with pytest.raises(ValueError, match="MATERIAL_EXPOSED"):
        validate(protocol, mutated)
