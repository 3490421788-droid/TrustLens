"""Purpose approval must precede file access and bind immutable payload identity."""

import hashlib
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.prepare_private_face_release import prepare
from scripts.private_face_consumption_gate import (
    PURPOSE,
    build_request,
    consume,
    request_bytes,
)
from tests.test_private_face_release import setup


@pytest.mark.parametrize(
    "purpose",
    ["formal_metrics", "supervised_training", "public_redistribution", PURPOSE],
)
def test_production_denies_without_data_access(tmp_path: Path, purpose: str) -> None:
    with (
        patch(
            "scripts.private_face_consumption_gate.load_approval",
            return_value={"status": "PENDING_INDEPENDENT_ADMISSION_REVIEW"},
        ),
        patch(
            "scripts.private_face_consumption_gate.build_request",
            side_effect=AssertionError("must not read private data"),
        ),
        pytest.raises(PermissionError),
    ):
        consume(tmp_path / "absent", "anything", purpose)


def test_owned_bytes_only_with_independent_fixture_approval(tmp_path: Path) -> None:
    root, anchor = setup(tmp_path)
    output = tmp_path / "release"
    with patch(
        "scripts.validate_private_face_dataset.load_anchor", return_value=anchor
    ):
        prepare(root, output, "fixture_v1")
        request, _ = build_request(output, "fixture_v1")
        assert request["consumer_authorized"] is False
        approval = {
            "status": "APPROVED_RESTRICTED_CONSUMPTION",
            "consumer_authorized": True,
            "purpose": PURPOSE,
            "formal_metric_eligible": False,
            "public_redistribution": False,
            "review_sha": "a" * 40,
            "data_version": "fixture_v1",
            "case_ids": [row["case_id"] for row in request["case_policies"]],
            "request_sha256": hashlib.sha256(request_bytes(request)).hexdigest(),
        }
        case_id = approval["case_ids"][0]
        with patch(
            "scripts.private_face_consumption_gate.load_approval", return_value=approval
        ):
            owned = consume(output, case_id, PURPOSE)
            assert len(owned) == 3
            assert all(isinstance(value, bytes) for value in owned.values())
            assert not any("source_cases" in name for name in owned)
            with pytest.raises(TypeError):
                owned["governance.json"] = b"changed"  # type: ignore[index]
            with pytest.raises(PermissionError, match="CASE_NOT_ADMITTED"):
                consume(output, "unregistered_case", PURPOSE)
            approval["request_sha256"] = "0" * 64
            with pytest.raises(PermissionError, match="IDENTITY_CHANGED"):
                consume(output, case_id, PURPOSE)


def test_modified_repository_policy_rejected(tmp_path: Path) -> None:
    from scripts.private_face_consumption_gate import load_approval

    path = tmp_path / "approval.json"
    path.write_bytes(b'{"consumer_authorized":true}')
    with (
        patch("scripts.private_face_consumption_gate.APPROVAL_PATH", path),
        pytest.raises(PermissionError, match="APPROVAL_NOT_FROZEN"),
    ):
        load_approval()
