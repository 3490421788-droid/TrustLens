"""Fail closed when the material inventory and review-coverage ledger drifts."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER = PROJECT_ROOT / "configs/data/material_review_ledger_v1.json"
DISPOSITIONS = {
    "queued_for_review",
    "awaiting_package",
    "reserve",
    "isolated",
    "external_limited",
    "formally_admitted",
}
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def load_ledger(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError("LEDGER_ROOT_NOT_OBJECT")
    return payload


def validate_package_receipts(
    record_id: str,
    packages: object,
    receipts: object,
    *,
    prefix: str,
) -> list[str]:
    if not isinstance(packages, list) or any(
        not isinstance(name, str) or not name for name in packages
    ):
        raise ValueError(f"{prefix}_PACKAGE_LIST_INVALID:{record_id}")
    if not isinstance(receipts, list):
        raise TypeError(f"{prefix}_PACKAGE_RECEIPTS_INVALID:{record_id}")

    zip_packages = {name for name in packages if name.endswith(".zip")}
    receipt_files: set[str] = set()
    for receipt in receipts:
        if not isinstance(receipt, dict):
            raise TypeError(f"{prefix}_PACKAGE_RECEIPT_NOT_OBJECT:{record_id}")
        file_name = receipt.get("file")
        if not isinstance(file_name, str) or file_name in receipt_files:
            raise ValueError(f"{prefix}_PACKAGE_RECEIPT_FILE_INVALID:{record_id}")
        receipt_files.add(file_name)
        if (
            not isinstance(receipt.get("size_bytes"), int)
            or receipt["size_bytes"] <= 0
            or not isinstance(receipt.get("sha256"), str)
            or SHA256_PATTERN.fullmatch(receipt["sha256"]) is None
            or not isinstance(receipt.get("drive_id"), str)
            or not receipt["drive_id"]
            or receipt.get("upload_status") != "uploaded_metadata_readback"
        ):
            raise ValueError(f"{prefix}_PACKAGE_RECEIPT_FIELDS_INVALID:{record_id}")
    if receipt_files != zip_packages:
        raise ValueError(f"{prefix}_PACKAGE_RECEIPT_COVERAGE_GAP:{record_id}")
    return packages


def validate_ledger(payload: dict[str, Any]) -> dict[str, int]:
    if payload.get("schema_version") != "trustlens_material_review_ledger_v1":
        raise ValueError("LEDGER_SCHEMA_VERSION_INVALID")
    records = payload.get("records")
    if not isinstance(records, list) or not records:
        raise ValueError("LEDGER_RECORDS_EMPTY")

    seen_ids: set[str] = set()
    totals = {name: 0 for name in DISPOSITIONS}
    for record in records:
        if not isinstance(record, dict):
            raise TypeError("LEDGER_RECORD_NOT_OBJECT")
        record_id = record.get("id")
        if not isinstance(record_id, str) or not record_id:
            raise ValueError("LEDGER_ID_INVALID")
        if record_id in seen_ids:
            raise ValueError(f"LEDGER_ID_DUPLICATE:{record_id}")
        seen_ids.add(record_id)

        total_units = record.get("total_units")
        disposition = record.get("disposition")
        if not isinstance(total_units, int) or total_units < 0:
            raise ValueError(f"TOTAL_UNITS_INVALID:{record_id}")
        if not isinstance(disposition, dict) or set(disposition) != DISPOSITIONS:
            raise ValueError(f"DISPOSITION_KEYS_INVALID:{record_id}")
        if any(
            not isinstance(value, int) or value < 0 for value in disposition.values()
        ):
            raise ValueError(f"DISPOSITION_VALUE_INVALID:{record_id}")
        if sum(disposition.values()) != total_units:
            raise ValueError(f"COVERAGE_GAP:{record_id}")
        for name, value in disposition.items():
            totals[name] += value

        packages = record.get("review_package_files")
        if not isinstance(packages, list) or any(
            not isinstance(name, str) or not name for name in packages
        ):
            raise ValueError(f"REVIEW_PACKAGE_LIST_INVALID:{record_id}")
        if disposition["queued_for_review"] and not packages:
            raise ValueError(f"QUEUED_WITHOUT_PACKAGE:{record_id}")
        validate_package_receipts(
            record_id,
            packages,
            record.get("package_receipts", []),
            prefix="REVIEW",
        )
        validate_package_receipts(
            record_id,
            record.get("support_package_files", []),
            record.get("support_package_receipts", []),
            prefix="SUPPORT",
        )
        if disposition["formally_admitted"]:
            if record.get("formal_admission_status") != "approved":
                raise ValueError(f"ADMISSION_STATUS_MISMATCH:{record_id}")
        elif record.get("formal_admission_status") == "approved":
            raise ValueError(f"EMPTY_APPROVAL:{record_id}")
        if (
            disposition["isolated"]
            and record.get("formal_admission_status") == "approved"
        ):
            raise ValueError(f"ISOLATED_APPROVED:{record_id}")
        if not isinstance(record.get("next_action"), str) or not record["next_action"]:
            raise ValueError(f"NEXT_ACTION_MISSING:{record_id}")

    totals["records"] = len(records)
    totals["total_units"] = sum(record["total_units"] for record in records)
    return totals


def check_private_packages(payload: dict[str, Any], private_root: Path) -> None:
    for entry in payload.get("local_remediation_receipts", []):
        receipt_path = (private_root / entry["relative_receipt_path"]).resolve()
        if not receipt_path.is_relative_to(private_root.resolve()):
            raise ValueError("LOCAL_REMEDIATION_RECEIPT_ESCAPED")
        data = receipt_path.read_bytes()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("LOCAL_REMEDIATION_RECEIPT_HASH_MISMATCH")
        receipt = json.loads(data)
        for name, details in receipt.get("files", {}).items():
            asset = (receipt_path.parent / name).resolve()
            if not asset.is_relative_to(receipt_path.parent):
                raise ValueError("LOCAL_REMEDIATION_MEMBER_ESCAPED")
            asset_bytes = asset.read_bytes()
            if (
                len(asset_bytes) != details["size_bytes"]
                or hashlib.sha256(asset_bytes).hexdigest() != details["sha256"]
            ):
                raise ValueError("LOCAL_REMEDIATION_MEMBER_HASH_OR_SIZE_MISMATCH")
    for record in payload["records"]:
        package_names = [
            *record["review_package_files"],
            *record.get("support_package_files", []),
        ]
        for name in package_names:
            if name.startswith("git-lfs:"):
                continue
            if not (private_root / name).is_file():
                raise FileNotFoundError(
                    f"PRIVATE_PACKAGE_MISSING:{record['id']}:{name}"
                )


def validate_inventory_audit(
    payload: dict[str, Any],
    audit_payload: dict[str, Any],
    *,
    audit_sha256: str | None = None,
) -> dict[str, int]:
    scope = payload.get("local_original_inventory_scope")
    if not isinstance(scope, dict):
        raise TypeError("LOCAL_INVENTORY_SCOPE_INVALID")
    record_ids = scope.get("record_ids")
    if (
        not isinstance(record_ids, list)
        or not record_ids
        or any(
            not isinstance(record_id, str) or not record_id for record_id in record_ids
        )
        or len(set(record_ids)) != len(record_ids)
    ):
        raise ValueError("LOCAL_INVENTORY_RECORD_IDS_INVALID")

    records_by_id = {record["id"]: record for record in payload["records"]}
    missing_ids = sorted(set(record_ids) - set(records_by_id))
    if missing_ids:
        raise ValueError(f"LOCAL_INVENTORY_RECORD_MISSING:{','.join(missing_ids)}")
    expected_references = 0
    for record_id in record_ids:
        count = records_by_id[record_id].get("original_file_references")
        if not isinstance(count, int) or count < 0:
            raise ValueError(f"ORIGINAL_FILE_REFERENCES_INVALID:{record_id}")
        expected_references += count

    if audit_payload.get("schema_version") != scope.get("audit_schema_version"):
        raise ValueError("LOCAL_INVENTORY_AUDIT_SCHEMA_MISMATCH")
    if audit_payload.get("source_reference_count") != expected_references:
        raise ValueError(
            "LOCAL_INVENTORY_REFERENCE_MISMATCH:"
            f"ledger={expected_references}:audit={audit_payload.get('source_reference_count')}"
        )
    if audit_payload.get("expected_file_failures") != 0:
        raise ValueError("LOCAL_INVENTORY_EXPECTED_FILE_FAILURES")
    if audit_payload.get("unregistered_file_count") != 0:
        raise ValueError("LOCAL_INVENTORY_UNREGISTERED_FILES")
    unique_hashes = audit_payload.get("unique_registered_original_hashes")
    if (
        not isinstance(unique_hashes, int)
        or not 0 < unique_hashes <= expected_references
    ):
        raise ValueError("LOCAL_INVENTORY_UNIQUE_HASH_COUNT_INVALID")
    receipt = scope.get("last_audit_receipt")
    if not isinstance(receipt, dict):
        raise TypeError("LOCAL_INVENTORY_AUDIT_RECEIPT_INVALID")
    if (
        receipt.get("source_reference_count") != expected_references
        or receipt.get("unique_registered_original_hashes") != unique_hashes
        or not isinstance(receipt.get("audited_at"), str)
        or not receipt["audited_at"]
        or not isinstance(receipt.get("summary_sha256"), str)
        or SHA256_PATTERN.fullmatch(receipt["summary_sha256"]) is None
    ):
        raise ValueError("LOCAL_INVENTORY_AUDIT_RECEIPT_FIELDS_INVALID")
    if audit_sha256 is not None and audit_sha256 != receipt["summary_sha256"]:
        raise ValueError("LOCAL_INVENTORY_AUDIT_HASH_MISMATCH")
    return {
        "source_reference_count": expected_references,
        "unique_registered_original_hashes": unique_hashes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    parser.add_argument("--private-root", type=Path)
    parser.add_argument("--inventory-audit-summary", type=Path)
    args = parser.parse_args()
    payload = load_ledger(args.ledger)
    summary = validate_ledger(payload)
    if args.private_root is not None:
        check_private_packages(payload, args.private_root.resolve())
    if args.inventory_audit_summary is not None:
        audit_path = args.inventory_audit_summary.resolve()
        audit_payload = load_ledger(audit_path)
        with audit_path.open("rb") as stream:
            audit_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
        summary.update(
            validate_inventory_audit(payload, audit_payload, audit_sha256=audit_sha256)
        )
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
