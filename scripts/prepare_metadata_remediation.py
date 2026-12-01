"""Create non-overwriting private Case derivatives with no image metadata."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.prepare_synthetic_material_review import contained, encoded
from src.schemas import Case, DatasetManifest, EvaluationGroundTruth
from src.source_quarantine import is_quarantined_image


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_png(data: bytes) -> tuple[bytes, dict[str, object]]:
    """Preserve displayed RGB pixels; apply recorded EXIF orientation only."""
    with Image.open(io.BytesIO(data)) as source:
        if getattr(source, "n_frames", 1) != 1:
            raise ValueError("MULTIFRAME_INPUT_REQUIRES_REVIEW")
        source.load()
        orientation = source.getexif().get(274, 1)
        baseline = ImageOps.exif_transpose(source).convert("RGB")
        pixels = baseline.tobytes()
        clean = Image.frombytes("RGB", baseline.size, pixels)
        stream = io.BytesIO()
        clean.save(stream, format="PNG")
        result = stream.getvalue()
    with Image.open(io.BytesIO(result)) as reopened:
        reopened.load()
        if reopened.info or reopened.getexif() or reopened.tobytes() != pixels:
            raise ValueError("METADATA_OR_PIXEL_READBACK_MISMATCH")
        size = reopened.size
    return result, {
        "input_sha256": digest(data),
        "output_sha256": digest(result),
        "operation": "exif_orientation_then_rgb_metadata_free_png",
        "input_exif_orientation": orientation,
        "width": size[0],
        "height": size[1],
        "display_rgb_pixel_sha256": digest(pixels),
        "pixel_readback_equal": True,
        "privacy_content_review_complete": False,
    }


def prepare(source: Path, output: Path) -> dict[str, object]:
    source, output = source.resolve(), output.resolve()
    if output.exists():
        raise FileExistsError("OUTPUT_EXISTS")
    if (
        output.is_relative_to(PROJECT_ROOT)
        or output.is_relative_to(source)
        or source.is_relative_to(output)
    ):
        raise ValueError("OUTPUT_MUST_BE_PRIVATE_AND_DISJOINT")
    index = json.loads((source / "admission_index.json").read_text(encoding="utf-8"))
    by_id = {row["sample_id"]: row for row in index}
    if len(index) != len(by_id):
        raise ValueError("INDEX_DUPLICATE")
    payloads: dict[str, bytes] = {}
    manifests = []
    labels = []
    chains = []
    for sample_id, row in by_id.items():
        # contained() rejects malicious index identifiers before any output write.
        case_path = contained(source, f"cases/{sample_id}/case.json")
        original_case_bytes = case_path.read_bytes()
        case = Case.model_validate_json(original_case_bytes)
        if case.case_id != sample_id:
            raise ValueError("CASE_INDEX_ID_MISMATCH")
        values = case.model_dump(mode="json")
        original_hashes = []
        for image in values["post"]["images"]:
            data = contained(case_path.parent, image["path"]).read_bytes()
            if digest(data) != image["sha256"] or is_quarantined_image(digest(data)):
                raise ValueError("SOURCE_IMAGE_HASH_INVALID")
            original_hashes.append(digest(data))
            png, chain = clean_png(data)
            image["path"] = f"images/{image['image_id']}.png"
            target = f"cases/{sample_id}/{image['path']}"
            contained(output, target)
            if target in payloads:
                raise ValueError("PAYLOAD_COLLISION")
            payloads[target] = png
            image["sha256"] = digest(png)
            original_hashes.append(digest(png))
            chains.append({"sample_id": sample_id, "output_path": target, **chain})
        candidate = Case.model_validate(values)
        payloads[f"cases/{sample_id}/case.json"] = encoded(
            candidate.model_dump(mode="json")
        )
        payloads[f"history/{sample_id}/case.json"] = original_case_bytes
        group = row.get("split_constraint_cluster") or row.get("group_id")
        if not group:
            raise ValueError("SOURCE_GROUP_MISSING")
        manifests.append(
            DatasetManifest.model_validate(
                {
                    "schema_version": "1.0",
                    "sample_id": sample_id,
                    "case_path": f"cases/{sample_id}/case.json",
                    "source_type": case.source_type,
                    "source_url_or_generation_source": "Private historical source registry; user declaration pending independent verification",
                    "license_or_permission": "user_declared_all_uses_independent_verification_pending",
                    "original_asset_sha256": sorted(set(original_hashes)),
                    "content_type": ["image", "text"],
                    "ground_truth_label": "indeterminate",
                    "forgery_type": [],
                    "forgery_steps": [],
                    "text_spans": [],
                    "image_mask_paths": [],
                    "comment_cluster_labels": {},
                    "generator_or_editor": "member_b_metadata_derivation_only",
                    "group_id": group,
                    "split": "train",
                    "data_version": "metadata_remediation_draft_v1",
                }
            ).model_dump(mode="json")
        )
        labels.append(
            EvaluationGroundTruth.model_validate(
                {
                    "schema_version": "1.0",
                    "sample_id": sample_id,
                    "dataset_version": "metadata_remediation_draft_v1",
                    "source_domain": "real",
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
                        "Permission, capture/edit history, privacy and independent review pending; train is only an unfrozen placeholder."
                    ],
                }
            ).model_dump(mode="json")
        )
    for name, rows in (
        ("candidate_manifest_DRAFT.jsonl", manifests),
        ("evaluation_ground_truth_DRAFT.jsonl", labels),
    ):
        payloads[name] = b"".join(
            (json.dumps(row, ensure_ascii=False) + "\n").encode() for row in rows
        )
    payloads["admission_index.json"] = encoded(index)
    payloads["derivation_chains.json"] = encoded(chains)
    payloads["receipt.json"] = encoded(
        {
            "schema_version": "metadata_remediation_v1",
            "formal_new_cases": 0,
            "split_frozen": False,
            "files": {
                name: {"sha256": digest(data), "size_bytes": len(data)}
                for name, data in payloads.items()
            },
        }
    )
    output.mkdir(parents=True)
    for name, data in payloads.items():
        destination = contained(output, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)
        if destination.read_bytes() != data:
            raise ValueError("OUTPUT_READBACK_MISMATCH")
    return {
        "case_count": len(index),
        "image_count": len(chains),
        "formal_new_cases": 0,
        "output": str(output),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.output)))


if __name__ == "__main__":
    main()
