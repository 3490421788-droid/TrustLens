import hashlib
import json
from pathlib import Path

import pytest

from scripts.validate_material_review_ledger import check_private_packages


def fixture(tmp_path: Path) -> dict:
    folder = tmp_path / "derived"
    folder.mkdir()
    (folder / "asset.bin").write_bytes(b"keep")
    data = json.dumps(
        {
            "files": {
                "asset.bin": {
                    "size_bytes": 4,
                    "sha256": hashlib.sha256(b"keep").hexdigest(),
                }
            }
        }
    ).encode()
    (folder / "receipt.json").write_bytes(data)
    return {
        "records": [],
        "local_remediation_receipts": [
            {
                "relative_receipt_path": "derived/receipt.json",
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        ],
    }


def test_bound_receipt_and_members_pass(tmp_path: Path) -> None:
    check_private_packages(fixture(tmp_path), tmp_path)


def test_member_changed_rejected(tmp_path: Path) -> None:
    payload = fixture(tmp_path)
    (tmp_path / "derived/asset.bin").write_bytes(b"changed")
    with pytest.raises(ValueError, match="MEMBER_HASH_OR_SIZE_MISMATCH"):
        check_private_packages(payload, tmp_path)


def test_receipt_changed_rejected(tmp_path: Path) -> None:
    payload = fixture(tmp_path)
    (tmp_path / "derived/receipt.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="RECEIPT_HASH_MISMATCH"):
        check_private_packages(payload, tmp_path)


def test_receipt_escape_rejected(tmp_path: Path) -> None:
    payload = fixture(tmp_path)
    payload["local_remediation_receipts"][0]["relative_receipt_path"] = (
        "../outside.json"
    )
    with pytest.raises(ValueError, match="RECEIPT_ESCAPED"):
        check_private_packages(payload, tmp_path)
