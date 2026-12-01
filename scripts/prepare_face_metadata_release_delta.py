"""Prepare metadata-only face derivatives; never change formal admission."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from scripts.audit_face_admission_payload import audit
from src.demo.image_release import inspect_release_image


def prepare(plan: dict[str, Any], roots: list[Path], output: Path) -> dict[str, Any]:
    checked = audit(plan, roots)
    if output.exists():
        raise FileExistsError("OUTPUT_ALREADY_EXISTS")
    transforms: list[dict[str, Any]] = []
    for row in checked["cases"]:
        if not any(image["release_error"] for image in row["images"]):
            continue
        source_case = Path(row["selected_case_path"])
        case_bytes = source_case.read_bytes()
        case = json.loads(case_bytes.decode("utf-8-sig"))
        destination = output / "case_overrides" / row["case_id"]
        destination.mkdir(parents=True)
        for ref in case["post"]["images"]:
            source = source_case.parent / ref["path"]
            payload = source.read_bytes()
            original_hash = hashlib.sha256(payload).hexdigest()
            if original_hash != ref["sha256"]:
                raise ValueError("SOURCE_CHANGED")
            target = destination / "images" / f"{ref['image_id']}.png"
            target.parent.mkdir(exist_ok=True)
            with Image.open(source) as opened:
                oriented = ImageOps.exif_transpose(opened).convert("RGB")
                clean = Image.frombytes("RGB", oriented.size, oriented.tobytes())
                clean.save(target, format="PNG")
                with Image.open(target) as saved:
                    saved.load()
                    if (
                        saved.size != oriented.size
                        or saved.tobytes() != oriented.tobytes()
                    ):
                        raise ValueError("PIXELS_CHANGED")
            result = target.read_bytes()
            inspect_release_image(result, ".png")
            if source.read_bytes() != payload or source_case.read_bytes() != case_bytes:
                raise ValueError("SOURCE_CHANGED_DURING_COPY")
            ref["path"] = f"images/{target.name}"
            ref["sha256"] = hashlib.sha256(result).hexdigest()
            transforms.append(
                {
                    "case_id": row["case_id"],
                    "image_id": ref["image_id"],
                    "input_sha256": original_hash,
                    "output_sha256": ref["sha256"],
                    "operation": "exif_orientation_then_rgb_metadata_strip_no_resize",
                    "oriented_rgb_pixels_equal": True,
                }
            )
        (destination / "case.json").write_text(
            json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    receipt = {
        "formal_new_cases": 0,
        "independent_derivative_review_pending": True,
        "transforms": transforms,
        "image_count": len(transforms),
    }
    output.mkdir(exist_ok=True)
    (output / "receipt.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--case-root", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                json.loads(args.plan.read_text(encoding="utf-8")),
                args.case_root,
                args.output,
            )
        )
    )


if __name__ == "__main__":
    main()
