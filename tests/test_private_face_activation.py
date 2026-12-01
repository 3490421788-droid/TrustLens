"""Activation proposals cannot silently change the production registry."""

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.prepare_private_face_activation import (
    REVIEW_SHA,
    prepare,
    proposed_registry,
)
from scripts.private_face_consumption_gate import PURPOSE, load_approval
from scripts.validate_private_face_dataset import expected_plan


def approved_fixture() -> bytes:
    return json.dumps(
        {
            "purpose": PURPOSE,
            "data_version": "face_restricted_release_candidate_2026-09-14_v1",
            "case_policies": expected_plan()["cases"],
            "case_count": 40,
            "image_count": 96,
            "person_group_count": 31,
            "files": {str(i): {} for i in range(179)},
            "consumer_authorized": False,
            "formal_metric_eligible": False,
            "public_redistribution": False,
            "training_started": False,
        }
    ).encode("utf-8")


def test_proposal_only_keeps_production_pending(tmp_path: Path) -> None:
    payload = approved_fixture()
    path = tmp_path / "request.json"
    path.write_bytes(payload)
    before = load_approval()
    pending = {
        **before,
        "status": "PENDING_INDEPENDENT_ADMISSION_REVIEW",
        "consumer_authorized": False,
    }
    with (
        patch(
            "scripts.prepare_private_face_activation.REQUEST_SHA256",
            hashlib.sha256(payload).hexdigest(),
        ),
        patch(
            "scripts.prepare_private_face_activation.load_approval",
            return_value=pending,
        ),
    ):
        receipt = prepare(path, tmp_path / "proposal")
    registry = json.loads((tmp_path / "proposal/proposed_registry.json").read_bytes())
    assert registry["review_sha"] == REVIEW_SHA
    assert registry["case_ids"] == [row["case_id"] for row in expected_plan()["cases"]]
    assert len(registry["case_ids"]) == 40
    assert receipt["status"] == "PENDING_ACTIVATION_RECHECK"
    assert receipt["actual_consumption_performed"] is False
    assert load_approval() == before
    assert pending["consumer_authorized"] is False


def test_unapproved_request_rejected() -> None:
    with pytest.raises(ValueError, match="NOT_A_APPROVED"):
        proposed_registry(b"{}")


@pytest.mark.parametrize("change", ["reorder", "remove", "purpose", "metric"])
def test_changed_scope_rejected_even_with_fixture_digest(change: str) -> None:
    request = json.loads(approved_fixture())
    if change == "reorder":
        request["case_policies"].reverse()
    elif change == "remove":
        request["case_policies"].pop()
    elif change == "purpose":
        request["purpose"] = "formal_metrics"
    else:
        request["formal_metric_eligible"] = True
    payload = json.dumps(request).encode("utf-8")
    with (
        patch(
            "scripts.prepare_private_face_activation.REQUEST_SHA256",
            hashlib.sha256(payload).hexdigest(),
        ),
        pytest.raises(ValueError, match="SCOPE_CHANGED"),
    ):
        proposed_registry(payload)
