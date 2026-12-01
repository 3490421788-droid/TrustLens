"""Construct private draft Cases from frozen Image2.5 groups; never approve labels."""

from __future__ import annotations

import argparse
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.prepare_metadata_remediation import digest
from scripts.prepare_synthetic_material_review import contained, encoded
from src.schemas import Case, DatasetManifest, EvaluationGroundTruth


def prepare(source_root: Path, output: Path) -> dict[str, object]:
    source_root, output = source_root.resolve(), output.resolve()
    if output.exists():
        raise FileExistsError("OUTPUT_EXISTS")
    if (
        output.is_relative_to(PROJECT_ROOT)
        or output.is_relative_to(source_root)
        or source_root.is_relative_to(output)
    ):
        raise ValueError("OUTPUT_MUST_BE_PRIVATE_AND_DISJOINT")
    payloads: dict[str, bytes] = {}
    manifests = []
    labels = []
    index = []
    seen_groups: set[str] = set()
    ingested_at = datetime.now(timezone.utc).isoformat()
    for batch in ("image25_pilot_v1", "image25_pilot_v2"):
        base = contained(source_root, f"data/source_material/{batch}")
        original_manifest = (base / "manifest.jsonl").read_bytes()
        variant_manifest = (base / "derived_variants/manifest.jsonl").read_bytes()
        sources = [
            json.loads(line) for line in original_manifest.splitlines() if line.strip()
        ]
        variants = [
            json.loads(line) for line in variant_manifest.splitlines() if line.strip()
        ]
        if len(sources) != 4 or len(variants) != 4:
            raise ValueError("EXPECTED_FOUR_GROUPS_PER_BATCH")
        by_parent = {row["parent_sample_id"]: row for row in variants}
        if len(by_parent) != 4 or set(by_parent) != {
            row["sample_id"] for row in sources
        }:
            raise ValueError("VARIANT_PARENT_COVERAGE_MISMATCH")
        payloads[f"history/{batch}/manifest.jsonl"] = original_manifest
        payloads[f"history/{batch}/variants.jsonl"] = variant_manifest
        for original in sources:
            variant = by_parent[original["sample_id"]]
            group = original["group_id"]
            if (
                group in seen_groups
                or variant["group_id"] != group
                or variant["input_sha256"] != original["asset_sha256"]
            ):
                raise ValueError("GROUP_OR_PARENT_HASH_INVALID")
            seen_groups.add(group)
            sample_id = f"case_candidate_{original['sample_id']}"
            prefix = f"cases/{sample_id}"
            image_hashes = []
            images = []
            sizes = []
            for image_id, role, path, expected in (
                ("before", "before", original["asset_path"], original["asset_sha256"]),
                ("after", "after", variant["output_path"], variant["output_sha256"]),
                ("mask", "mask", variant["mask_path"], variant["mask_sha256"]),
            ):
                data = contained(source_root, path).read_bytes()
                if digest(data) != expected:
                    raise ValueError("ASSET_HASH_MISMATCH")
                with Image.open(io.BytesIO(data)) as decoded:
                    decoded.load()
                    sizes.append(decoded.size)
                    if image_id == "mask" and decoded.mode != "L":
                        raise ValueError("MASK_MODE_INVALID")
                relative = f"images/{image_id}.png"
                payloads[f"{prefix}/{relative}"] = data
                if image_id != "mask":
                    images.append(
                        {
                            "image_id": image_id,
                            "role": role,
                            "path": relative,
                            "sha256": expected,
                        }
                    )
                    image_hashes.append(expected)
            if len(set(sizes)) != 1:
                raise ValueError("IMAGE_MASK_DIMENSION_MISMATCH")
            case = Case.model_validate(
                {
                    "schema_version": "1.0",
                    "case_id": sample_id,
                    "source_type": "self_created_fully_synthetic",
                    "post": {
                        "content": "请核对这组视觉素材的外观与文字信息，并说明可见证据及判断限制。",
                        "images": images,
                    },
                    "comments": [],
                    "metadata": {
                        "platform": "private_synthetic_review",
                        "product_name": None,
                        "ingested_at": ingested_at,
                    },
                }
            )
            payloads[f"{prefix}/case.json"] = encoded(case.model_dump(mode="json"))
            payloads[f"{prefix}/production_provenance.json"] = encoded(
                {
                    "original": original,
                    "variant": variant,
                    "source_manifest_sha256": digest(original_manifest),
                    "variant_manifest_sha256": digest(variant_manifest),
                }
            )
            manifests.append(
                DatasetManifest.model_validate(
                    {
                        "schema_version": "1.0",
                        "sample_id": sample_id,
                        "case_path": f"{prefix}/case.json",
                        "source_type": case.source_type,
                        "source_url_or_generation_source": original[
                            "generation_interface"
                        ],
                        "license_or_permission": "user_declared_all_uses_independent_verification_pending",
                        "original_asset_sha256": sorted(set(image_hashes)),
                        "content_type": ["image", "text"],
                        "ground_truth_label": "indeterminate",
                        "forgery_type": [],
                        "forgery_steps": [],
                        "text_spans": [],
                        "image_mask_paths": [f"{prefix}/images/mask.png"],
                        "comment_cluster_labels": {},
                        "generator_or_editor": "member_b_frozen_asset_case_packaging",
                        "group_id": group,
                        "split": "train",
                        "data_version": "image25_case_remediation_draft_v1",
                    }
                ).model_dump(mode="json")
            )
            labels.append(
                EvaluationGroundTruth.model_validate(
                    {
                        "schema_version": "1.0",
                        "sample_id": sample_id,
                        "dataset_version": "image25_case_remediation_draft_v1",
                        "source_domain": "synthetic",
                        "case_label": "indeterminate",
                        "case_label_quality": "weak",
                        "review": {
                            "status": "draft",
                            "created_by_role": "member_b",
                            "reviewed_by_roles": [],
                            "approved_at": None,
                        },
                        "masks": [],
                        "claims": [],
                        "comment_clusters": [],
                        "limitations": [
                            "Masks are Evidence only; permission and independent labels pending; train is unfrozen placeholder; exact model provenance unchanged."
                        ],
                    }
                ).model_dump(mode="json")
            )
            index.append(
                {
                    "sample_id": sample_id,
                    "group_id": group,
                    "split": None,
                    "split_frozen": False,
                    "formal_admission": False,
                    "exact_model_id": original["exact_model_id"],
                    "review_status": "draft",
                }
            )
    for name, rows in (
        ("candidate_manifest_DRAFT.jsonl", manifests),
        ("evaluation_ground_truth_DRAFT.jsonl", labels),
    ):
        payloads[name] = b"".join(
            (json.dumps(row, ensure_ascii=False) + "\n").encode() for row in rows
        )
    payloads["admission_index.json"] = encoded(index)
    payloads["receipt.json"] = encoded(
        {
            "schema_version": "image25_case_remediation_v1",
            "formal_new_cases": 0,
            "files": {
                name: {"sha256": digest(data), "size_bytes": len(data)}
                for name, data in payloads.items()
            },
        }
    )
    output.mkdir(parents=True)
    for name, data in payloads.items():
        path = contained(output, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        if path.read_bytes() != data:
            raise ValueError("OUTPUT_READBACK_MISMATCH")
    return {
        "case_count": len(index),
        "image_count": 16,
        "mask_count": 8,
        "formal_new_cases": 0,
        "output": str(output),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source_root, args.output)))


if __name__ == "__main__":
    main()
