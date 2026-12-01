"""Resolve face release overlays and audit payload without admitting data."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image

from src.demo.image_release import ReleaseImageError, inspect_release_image


def audit(plan: dict[str, Any], roots: list[Path]) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in plan["cases"]:
        case_id = row["case_id"]
        if (
            not case_id
            or any(char in case_id for char in "/\\:")
            or case_id in {".", ".."}
        ):
            raise ValueError("UNSAFE_CASE_ID")
        if case_id in seen:
            raise ValueError("DUPLICATE_CASE_ID")
        seen.add(case_id)
        candidates = [root / case_id / "case.json" for root in roots]
        case_path = next((p for p in candidates if p.is_file()), None)
        if case_path is None:
            raise ValueError(f"CASE_MISSING:{case_id}")
        case = json.loads(case_path.read_text(encoding="utf-8-sig"))
        if case["case_id"] != case_id:
            raise ValueError("CASE_ID_MISMATCH")
        images: list[dict[str, Any]] = []
        image_ids: set[str] = set()
        for ref in case["post"]["images"]:
            if ref["image_id"] in image_ids:
                raise ValueError("DUPLICATE_IMAGE_ID")
            image_ids.add(ref["image_id"])
            path = (case_path.parent / ref["path"]).resolve()
            if not path.is_relative_to(case_path.parent.resolve()):
                raise ValueError("IMAGE_PATH_ESCAPED")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != ref["sha256"]:
                raise ValueError(f"IMAGE_HASH_MISMATCH:{case_id}:{ref['image_id']}")
            release_error: str | None = None
            try:
                inspect_release_image(path.read_bytes(), path.suffix)
            except ReleaseImageError as exc:
                release_error = exc.code
            with Image.open(path) as image:
                image.load()
                metadata = sorted(set(image.info) & {"exif", "xmp", "icc_profile"})
                metadata.extend(sorted(getattr(image, "text", {})))
                images.append(
                    {
                        "image_id": ref["image_id"],
                        "sha256": digest,
                        "size": list(image.size),
                        "format": image.format,
                        "mode": image.mode,
                        "metadata_keys": metadata,
                        "exif_tag_ids": sorted(image.getexif()),
                        "gps_ifd_present": 34853 in image.getexif(),
                        "release_error": release_error,
                    }
                )
        results.append(
            {"case_id": case_id, "selected_case_path": str(case_path), "images": images}
        )
    return {
        "status": "hash_and_decode_passed",
        "case_count": len(results),
        "image_count": sum(len(row["images"]) for row in results),
        "metadata_review_count": sum(
            bool(image["metadata_keys"]) for row in results for image in row["images"]
        ),
        "formal_new_cases": 0,
        "release_blocker_count": sum(
            image["release_error"] is not None
            for row in results
            for image in row["images"]
        ),
        "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--case-root", type=Path, action="append", required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    print(json.dumps(audit(plan, args.case_root), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
