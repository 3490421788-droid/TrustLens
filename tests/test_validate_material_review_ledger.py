import copy
import json
from pathlib import Path

import pytest

from scripts.validate_material_review_ledger import (
    DEFAULT_LEDGER,
    check_private_packages,
    load_ledger,
    validate_inventory_audit,
    validate_ledger,
)


def ledger() -> dict[str, object]:
    return load_ledger(DEFAULT_LEDGER)


def test_current_ledger_has_no_coverage_gap() -> None:
    summary = validate_ledger(ledger())
    assert summary["records"] == 12
    assert summary["formally_admitted"] == 0
    assert summary["isolated"] == 37


def test_coverage_gap_is_rejected() -> None:
    payload = copy.deepcopy(ledger())
    payload["records"][0]["disposition"]["queued_for_review"] -= 1
    with pytest.raises(ValueError, match="COVERAGE_GAP:old-private-face"):
        validate_ledger(payload)


def test_queued_material_requires_a_package() -> None:
    payload = copy.deepcopy(ledger())
    payload["records"][0]["review_package_files"] = []
    with pytest.raises(ValueError, match="QUEUED_WITHOUT_PACKAGE:old-private-face"):
        validate_ledger(payload)


def test_uploaded_zip_requires_complete_receipt() -> None:
    payload = copy.deepcopy(ledger())
    payload["records"][0]["package_receipts"] = []
    with pytest.raises(ValueError, match="REVIEW_PACKAGE_RECEIPT_COVERAGE_GAP"):
        validate_ledger(payload)


def test_support_zip_requires_complete_receipt() -> None:
    payload = copy.deepcopy(ledger())
    record = payload["records"][4]
    record["support_package_receipts"] = []
    with pytest.raises(ValueError, match="SUPPORT_PACKAGE_RECEIPT_COVERAGE_GAP"):
        validate_ledger(payload)


def test_approval_requires_admitted_units() -> None:
    payload = copy.deepcopy(ledger())
    payload["records"][0]["formal_admission_status"] = "approved"
    with pytest.raises(ValueError, match="EMPTY_APPROVAL:old-private-face"):
        validate_ledger(payload)


def test_private_package_check_fails_closed(tmp_path: Path) -> None:
    payload = {
        "records": [
            {"id": "sample", "review_package_files": ["missing.zip"]}
        ]
    }
    with pytest.raises(FileNotFoundError, match="PRIVATE_PACKAGE_MISSING"):
        check_private_packages(payload, tmp_path)


def test_private_support_package_check_fails_closed(tmp_path: Path) -> None:
    payload = {
        "records": [
            {
                "id": "sample",
                "review_package_files": [],
                "support_package_files": ["missing-support.zip"],
            }
        ]
    }
    with pytest.raises(FileNotFoundError, match="PRIVATE_PACKAGE_MISSING"):
        check_private_packages(payload, tmp_path)


def inventory_audit_payload(payload: dict[str, object]) -> dict[str, object]:
    records = {record["id"]: record for record in payload["records"]}
    record_ids = payload["local_original_inventory_scope"]["record_ids"]
    references = sum(records[record_id]["original_file_references"] for record_id in record_ids)
    return {
        "schema_version": "material_omission_audit_v1",
        "source_reference_count": references,
        "unique_registered_original_hashes": references - 7,
        "expected_file_failures": 0,
        "unregistered_file_count": 0,
    }


def test_local_inventory_audit_closes_ledger_source_references() -> None:
    payload = ledger()
    audit_sha256 = payload["local_original_inventory_scope"]["last_audit_receipt"][
        "summary_sha256"
    ]
    result = validate_inventory_audit(
        payload, inventory_audit_payload(payload), audit_sha256=audit_sha256
    )
    assert result == {
        "source_reference_count": 574,
        "unique_registered_original_hashes": 567,
    }


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("source_reference_count", 573, "LOCAL_INVENTORY_REFERENCE_MISMATCH"),
        ("expected_file_failures", 1, "LOCAL_INVENTORY_EXPECTED_FILE_FAILURES"),
        ("unregistered_file_count", 1, "LOCAL_INVENTORY_UNREGISTERED_FILES"),
    ],
)
def test_local_inventory_audit_fails_closed(
    field: str, value: int, error: str
) -> None:
    payload = ledger()
    audit = inventory_audit_payload(payload)
    audit[field] = value
    with pytest.raises(ValueError, match=error):
        validate_inventory_audit(payload, audit)


def test_local_inventory_audit_rejects_unfrozen_summary() -> None:
    payload = ledger()
    with pytest.raises(ValueError, match="LOCAL_INVENTORY_AUDIT_HASH_MISMATCH"):
        validate_inventory_audit(
            payload, inventory_audit_payload(payload), audit_sha256="0" * 64
        )


def test_ledger_is_stable_utf8_json() -> None:
    payload = ledger()
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    assert encoded
