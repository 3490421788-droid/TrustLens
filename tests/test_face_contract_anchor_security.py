import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from scripts.prepare_private_face_dataset import build
from tests.test_private_face_dataset import fixture, inspect


def save(path: Path, data: Any) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8", newline="\n"
    )


def rehash(root: Path) -> None:
    governance_path = root / "governance.json"
    governance = json.loads(governance_path.read_text(encoding="utf-8"))
    for row in governance["case_provenance"]:
        row["prepared_case_sha256"] = hashlib.sha256(
            (root / "cases" / row["case_id"] / "case.json").read_bytes()
        ).hexdigest()
        row["source_case_sha256"] = hashlib.sha256(
            (root / "source_cases" / row["case_id"] / "case.json").read_bytes()
        ).hexdigest()
    save(governance_path, governance)
    receipt_path = root / "receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    for name, suffix in (("governance", "json"), ("manifest", "jsonl")):
        receipt[f"{name}_sha256"] = hashlib.sha256(
            (root / f"{name}.{suffix}").read_bytes()
        ).hexdigest()
    save(receipt_path, receipt)


@pytest.mark.parametrize(
    "field,value",
    [
        ("license_or_permission", "public_and_metrics"),
        ("source_url_or_generation_source", "fabricated_source"),
        ("source_type", "fabricated_source"),
        ("content_type", ["image"]),
        ("generator_or_editor", "verified_editor"),
        ("data_version", "new_version"),
        ("original_asset_sha256", ["0" * 64]),
    ],
)
def test_manifest_field_mutation_rejected_after_full_rehash(
    tmp_path: Path, field: str, value: Any
) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    path = root / "manifest.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    rows[0][field] = value
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8", newline="\n"
    )
    rehash(root)
    with pytest.raises(ValueError, match="FROZEN_MANIFEST_FIELDS"):
        inspect(root, plan)


@pytest.mark.parametrize(
    "mutation", ["content", "source", "image", "crlf", "bom", "isolated_cr"]
)
def test_identity_and_encoding_mutations_rejected_after_full_rehash(
    tmp_path: Path, mutation: str
) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    case_id = plan["cases"][0]["case_id"]
    path = root / "cases" / case_id / "case.json"
    if mutation == "source":
        save(root / "source_cases" / case_id / "case.json", {"fabricated": True})
    elif mutation in {"content", "image"}:
        case = json.loads(path.read_text(encoding="utf-8"))
        if mutation == "content":
            case["post"]["content"] = "Not present in frozen source."
        else:
            image_path = path.parent / case["post"]["images"][0]["path"]
            Image.new("RGB", (4, 3), "blue").save(image_path)
            case["post"]["images"][0]["sha256"] = hashlib.sha256(
                image_path.read_bytes()
            ).hexdigest()
        save(path, case)
    else:
        payload = path.read_bytes()
        if mutation == "crlf":
            payload = payload.replace(b"\n", b"\r\n")
        elif mutation == "bom":
            payload = b"\xef\xbb\xbf" + payload
        else:
            payload = payload.replace(b"\n", b"\r", 1)
        path.write_bytes(payload)
    rehash(root)
    with pytest.raises(ValueError, match="FROZEN_|UTF8_LF"):
        inspect(root, plan)
