"""Confirm approved production metadata only; never access private data or consume."""

import hashlib
import json

from scripts.prepare_private_face_activation import REQUEST_SHA256, REVIEW_SHA, VERSION
from scripts.private_face_consumption_gate import (
    APPROVAL_PATH,
    APPROVAL_SHA256,
    PURPOSE,
    load_approval,
)
from scripts.validate_private_face_dataset import expected_plan


def test_production_registry_exact_approved_bytes() -> None:
    payload = APPROVAL_PATH.read_bytes()
    assert len(payload) == 1812
    assert b"\r" not in payload and not payload.startswith(b"\xef\xbb\xbf")
    assert (
        hashlib.sha256(payload).hexdigest()
        == APPROVAL_SHA256
        == "e03d917bd610c4333123850d83727d62ab12aa93b7ebdb6d00410593636732a5"
    )
    registry = json.loads(payload)
    assert load_approval() == registry
    assert registry["status"] == "APPROVED_RESTRICTED_CONSUMPTION"
    assert registry["request_sha256"] == REQUEST_SHA256
    assert registry["review_sha"] == REVIEW_SHA
    assert registry["purpose"] == PURPOSE
    assert registry["data_version"] == VERSION
    assert registry["case_ids"] == [row["case_id"] for row in expected_plan()["cases"]]
    assert len(registry["case_ids"]) == len(set(registry["case_ids"])) == 40
    assert registry["consumer_authorized"] is True
    assert registry["formal_metric_eligible"] is False
    assert registry["public_redistribution"] is False
