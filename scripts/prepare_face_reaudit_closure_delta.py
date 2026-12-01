"""Build the private five-Case face re-audit closure delta."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

CASE_IDS = (
    "case_candidate_real_009",
    "case_candidate_real_013",
    "case_candidate_real_017",
    "case_candidate_real_020",
    "case_candidate_real_026",
)
OLD_CASE_IDS = frozenset(CASE_IDS[:3])


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def clean_png(source: Path, destination: Path) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        size = list(image.size)
        image.info.clear()
        image.save(destination, format="PNG", compress_level=6)
    with Image.open(destination) as checked:
        checked.load()
        forbidden = {"exif", "xmp", "icc_profile"}.intersection(checked.info)
        text_keys = set(getattr(checked, "text", {}))
        if checked.mode != "RGB" or forbidden or text_keys:
            raise ValueError(f"DERIVATIVE_METADATA_INVALID:{destination}")
    return {
        "sha256": sha256(destination),
        "size_bytes": destination.stat().st_size,
        "size": size,
        "mode": "RGB",
        "format": "PNG",
        "metadata_removed": ["EXIF", "XMP", "ICC", "text"],
    }


def original_hashes(case_root: Path, transform: dict[str, Any]) -> dict[str, str]:
    rows = transform.get("transforms", [])
    if rows and "verified_original_sha256" in rows[0]:
        return {row["image_id"]: row["verified_original_sha256"] for row in rows}
    if rows and "input_sha256" in rows[0]:
        return {row["image_id"]: row["input_sha256"] for row in rows}
    registry = transform["source_registry"]
    by_hash = {row["sha256"]: row["sha256"] for row in registry["assets"]}
    result: dict[str, str] = {}
    case = load_json(case_root / "case.json")
    for image in case["post"]["images"]:
        if image["sha256"] not in by_hash:
            raise ValueError(
                f"ORIGINAL_HASH_NOT_FOUND:{case_root.name}:{image['image_id']}"
            )
        result[image["image_id"]] = image["sha256"]
    return result


def build(
    *, old_root: Path, delta_v2_root: Path, output_root: Path, recorded_at: str
) -> dict[str, Any]:
    if output_root.exists():
        raise FileExistsError(f"OUTPUT_ALREADY_EXISTS:{output_root}")
    parsed = datetime.fromisoformat(recorded_at)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("RECORDED_AT_MUST_HAVE_TIMEZONE")

    binding = load_json(delta_v2_root / "binding.json")
    group_rows = {row["source_group"]: row for row in binding["groups"]}
    output_root.mkdir(parents=True)
    cases: list[dict[str, Any]] = []

    for case_id in CASE_IDS:
        if case_id in OLD_CASE_IDS:
            source_root = old_root / "cases" / case_id
        else:
            source_root = delta_v2_root / "case_overrides" / case_id
        case = load_json(source_root / "case.json")
        previous_refs = {row["image_id"]: row for row in case["post"]["images"]}
        previous_transform = load_json(
            source_root / "source_confirmation_transform.json"
        )
        originals = original_hashes(source_root, previous_transform)
        if "source_group" in previous_transform:
            source_group = previous_transform["source_group"]
        else:
            source_group = previous_transform["source_registry"]["group_id"]
        binding_row = group_rows[source_group]

        transforms: list[dict[str, Any]] = []
        new_refs: list[dict[str, Any]] = []
        for image in case["post"]["images"]:
            image_id = image["image_id"]
            source_path = source_root / image["path"]
            manual_hash = sha256(source_path)
            destination = (
                output_root / "case_overrides" / case_id / "images" / f"{image_id}.png"
            )
            release = clean_png(source_path, destination)
            new_ref = dict(image)
            new_ref["path"] = f"images/{image_id}.png"
            new_ref["sha256"] = release["sha256"]
            new_refs.append(new_ref)
            transforms.append(
                {
                    "image_id": image_id,
                    "verified_original_sha256": originals[image_id],
                    "previous_release_sha256": previous_refs[image_id]["sha256"],
                    "user_overwrite_sha256": manual_hash,
                    "user_edit_method": "user_manual_crop_or_solid_occlusion",
                    "exact_edit_parameters": None,
                    "clean_release": release,
                    "review_status": "pending_A_independent_original_size_visual_review",
                }
            )

        case["post"]["images"] = new_refs
        case.setdefault("metadata", {})["remediation_version"] = (
            "face_reaudit_closure_delta_2026-09-13_v3"
        )
        case["metadata"]["formal_admission"] = False
        case["metadata"]["review_status"] = "pending_A_independent_review"
        target = output_root / "case_overrides" / case_id
        write_json(target / "case.json", case)
        chain = {
            "schema_version": "face_reaudit_closure_derivation_v1",
            "case_id": case_id,
            "source_group": source_group,
            "person_group": binding_row["person_group"],
            "privacy_decision": "redact",
            "transforms": transforms,
            "local_original_size_visual_check": "passed",
            "independent_visual_clearance": False,
        }
        write_json(target / "source_confirmation_transform.json", chain)
        cases.append(
            {
                "case_id": case_id,
                "source_group": source_group,
                "person_group": binding_row["person_group"],
                "case_path": f"case_overrides/{case_id}/case.json",
                "case_sha256": sha256(target / "case.json"),
                "image_count": len(new_refs),
            }
        )

    index = {
        "schema_version": "face_reaudit_closure_delta_v3",
        "recorded_at": recorded_at,
        "base_delta": {
            "name": "a_reaudit_face_delta_2026-09-13_v2",
            "zip_sha256": "ecb8de1ec04dd8da900ef27661e61463f4c65294c165277b91f105f109c29967",
        },
        "a_review_base": "a/A-FORMAL-DATA-REAUDIT-2026-09-13@ec3d38ad3d8fc254ec8b99fd94ee622783c48135",
        "case_count": len(cases),
        "image_count": sum(row["image_count"] for row in cases),
        "cases": cases,
        "formal_admission": False,
        "split_frozen": False,
        "independent_review_pending": True,
        "limitations": [
            "Manual crop or solid-occlusion parameters were not recorded by the editor.",
            "Local visual clearance is preparation evidence, not A approval.",
            "Images remain indeterminate/weak until a separate admission commit is approved.",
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
    parser.add_argument("--old-root", type=Path, required=True)
    parser.add_argument("--delta-v2-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--recorded-at", required=True)
    args = parser.parse_args()
    result = build(
        old_root=args.old_root,
        delta_v2_root=args.delta_v2_root,
        output_root=args.output_root,
        recorded_at=args.recorded_at,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
