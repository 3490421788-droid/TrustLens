"""Build a private, fail-closed face admission remediation delta for A review."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def clean_png(source: Path, destination: Path) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        image.save(destination, format="PNG", compress_level=6)
        size = list(image.size)
    with Image.open(destination) as checked:
        checked.load()
        if checked.mode != "RGB" or checked.info.get("exif"):
            raise ValueError(f"DERIVATIVE_METADATA_OR_MODE_INVALID:{destination}")
    return {
        "sha256": sha256(destination),
        "size_bytes": destination.stat().st_size,
        "size": size,
        "mode": "RGB",
        "format": "PNG",
        "metadata_removed": ["EXIF", "XMP", "text"],
    }


def build_delta(
    *,
    old_face_root: Path,
    first_face_root: Path,
    binding_path: Path,
    provenance_path: Path,
    heif_root: Path,
    output_root: Path,
    recorded_at: str,
) -> dict[str, Any]:
    if output_root.exists():
        raise FileExistsError(f"OUTPUT_ALREADY_EXISTS:{output_root}")
    parsed_time = datetime.fromisoformat(recorded_at)
    if parsed_time.tzinfo is None or parsed_time.utcoffset() is None:
        raise ValueError("RECORDED_AT_MUST_HAVE_TIMEZONE")

    binding = load_json(binding_path)
    provenance = load_json(provenance_path)
    old_index = load_json(old_face_root / "admission_index.json")
    first_index = load_json(first_face_root / "admission_index.json")
    groups = {row["source_group"]: row for row in binding["groups"]}
    provenance_by_hash = {
        row["original_sha256"]: row for row in provenance["images"]
    }
    if len(provenance_by_hash) != len(provenance["images"]):
        raise ValueError("PROVENANCE_ORIGINAL_HASH_DUPLICATE")

    output_root.mkdir(parents=True)
    case_overrides: list[dict[str, Any]] = []
    for item in old_index:
        source_group = item["group_id"]
        group = groups.get(source_group)
        if group is None:
            raise ValueError(f"BINDING_GROUP_MISSING:{source_group}")
        if group["privacy_decision"] != "redact":
            continue
        case_id = item["sample_id"]
        source_case_root = old_face_root / "cases" / case_id
        transform = load_json(source_case_root / "source_confirmation_transform.json")
        case = load_json(source_case_root / "case.json")
        new_images: list[dict[str, Any]] = []
        new_transforms: list[dict[str, Any]] = []
        for image_ref, old_transform in zip(
            case["post"]["images"], transform["transforms"], strict=True
        ):
            original_hash = old_transform["input_sha256"]
            provenance_row = provenance_by_hash.get(original_hash)
            if provenance_row is None:
                raise ValueError(f"MANUAL_PROVENANCE_MISSING:{case_id}:{original_hash}")
            manual_path = Path(provenance_row["manual_path"])
            if sha256(manual_path) != provenance_row["manual_sha256"]:
                raise ValueError(f"MANUAL_HASH_MISMATCH:{manual_path}")
            destination = (
                output_root
                / "case_overrides"
                / case_id
                / "images"
                / Path(image_ref["path"]).name
            )
            derivative = clean_png(manual_path, destination)
            new_ref = dict(image_ref)
            new_ref["path"] = f"images/{destination.name}"
            new_ref["sha256"] = derivative["sha256"]
            new_images.append(new_ref)
            new_transforms.append(
                {
                    "image_id": image_ref["image_id"],
                    "verified_original_sha256": original_hash,
                    "verified_original_backup_reference": (
                        "provenance/manual_face_provenance.json#images"
                    ),
                    "manual_privacy_edit_sha256": provenance_row["manual_sha256"],
                    "manual_edit_parameters": None,
                    "manual_edit_method": "user_manual_edit_or_unchanged_copy",
                    "clean_png": derivative,
                    "review_status": "pending_A_independent_visual_review",
                }
            )
        case["post"]["images"] = new_images
        case.setdefault("metadata", {})["remediation_version"] = (
            "face_admission_delta_2026-09-13_v2"
        )
        case["metadata"]["formal_admission"] = False
        case["metadata"]["review_status"] = "pending_A_independent_review"
        target_case_root = output_root / "case_overrides" / case_id
        write_json(target_case_root / "case.json", case)
        chain = {
            "schema_version": "face_manual_privacy_derivation_v1",
            "case_id": case_id,
            "source_group": source_group,
            "person_group": group["person_group"],
            "user_scope_verbatim": group["user_scope_verbatim"],
            "privacy_decision": "redact",
            "transforms": new_transforms,
            "independent_visual_clearance": False,
        }
        write_json(target_case_root / "source_confirmation_transform.json", chain)
        case_overrides.append(
            {
                "case_id": case_id,
                "source_group": source_group,
                "person_group": group["person_group"],
                "case_path": f"case_overrides/{case_id}/case.json",
                "case_sha256": sha256(target_case_root / "case.json"),
                "image_count": len(new_images),
            }
        )

    governance: list[dict[str, Any]] = []
    for batch_name, index in (("old", old_index), ("first", first_index)):
        for item in index:
            group_id = item["group_id"]
            group = groups.get(group_id)
            if group is None:
                raise ValueError(f"BINDING_GROUP_MISSING:{group_id}")
            governance.append(
                {
                    "case_id": item["sample_id"],
                    "batch": batch_name,
                    "source_group": group_id,
                    "person_group": group["person_group"],
                    "identity_basis": "user_declared_not_independently_verified",
                    "photographer_rights_relation": "friend_user_statement",
                    "subject_consent": "user_declared_all_scopes",
                    "allowed_uses_declared": [
                        "internal_training",
                        "competition_testing",
                        "competition_demo_video_ppt_live",
                        "public_redistribution",
                    ],
                    "rights_holder_authority_verified": False,
                    "privacy_decision": group["privacy_decision"],
                    "review_status": "pending_A_independent_review",
                    "label": "indeterminate",
                    "label_quality": "weak",
                    "formal_admission": False,
                    "split": None,
                    "split_frozen": False,
                    "created_by_role": "B_material_preparer",
                    "reviewed_by_role": None,
                    "reviewed_at": None,
                }
            )
    if len(governance) != 40 or len({row["case_id"] for row in governance}) != 40:
        raise ValueError("FACE_CASE_COVERAGE_MUST_EQUAL_40")

    shutil.copy2(binding_path, output_root / "binding.json")
    shutil.copy2(provenance_path, output_root / "manual_face_provenance.json")
    shutil.copytree(heif_root, output_root / "heif_decode_evidence")
    write_json(output_root / "case_governance_DRAFT.json", governance)
    index = {
        "schema_version": "face_admission_delta_v2",
        "recorded_at": recorded_at,
        "base_packages": [
            {
                "name": "first_batch_face_formal_review_2026-09-13_v1.zip",
                "sha256": "505dbe3fc6e7cc32557474869d4245961fc17e11d00bd690489f3d19bfe35cd1",
            },
            {
                "name": "old_face_formal_review_2026-09-13_v1",
                "parts_sha256": [
                    "fd56adf64b0ec07f88604bef04a17eebde1313e794b9b3db1937c39935b6176d",
                    "39e79cfb2d25d6fc06519dee8fac1ea34c5ae63f632480eef03e12dfcdc5cf79",
                    "d3de6bab73a258f3db4d4cd8482a45b3b7d33fed646cfa0cf07c7a0f17a3e9da",
                    "a0c6d0b22b46240cd36950fc2e75b3afdc254e5a9a9f61020f21b0ee89d372ee",
                ],
            },
        ],
        "case_count": 40,
        "case_override_count": len(case_overrides),
        "case_overrides": case_overrides,
        "formal_admission": False,
        "split_frozen": False,
        "independent_review_pending": True,
        "limitations": [
            "User declarations are evidence for review, not independent approval.",
            "Manual edit parameters are unknown; original and edited hashes are retained.",
            "Seven residual visual findings remain disclosed for A review.",
        ],
    }
    write_json(output_root / "admission_delta_index.json", index)

    files: dict[str, dict[str, Any]] = {}
    for path in sorted(output_root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(output_root).as_posix()
            files[rel] = {"sha256": sha256(path), "size_bytes": path.stat().st_size}
    receipt = {
        "schema_version": "private_review_receipt_v1",
        "files": files,
        "managed_file_count": len(files),
        "formal_new_cases": 0,
    }
    write_json(output_root / "receipt.json", receipt)
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old-face-root", type=Path, required=True)
    parser.add_argument("--first-face-root", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--provenance", type=Path, required=True)
    parser.add_argument("--heif-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--recorded-at", required=True)
    args = parser.parse_args()
    result = build_delta(
        old_face_root=args.old_face_root,
        first_face_root=args.first_face_root,
        binding_path=args.binding,
        provenance_path=args.provenance,
        heif_root=args.heif_root,
        output_root=args.output_root,
        recorded_at=args.recorded_at,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
