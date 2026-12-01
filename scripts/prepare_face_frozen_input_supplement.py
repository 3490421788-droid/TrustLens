"""Copy six exact frozen inputs for private independent metadata audit only."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps


def build(source_root: Path, release_root: Path, output: Path) -> dict[str, Any]:
    receipt = json.loads((release_root / "receipt.json").read_text(encoding="utf-8"))
    transforms = receipt["transforms"]
    expected = {
        (f"case_candidate_real_{n}", f"img_{i:02}")
        for n in ("012", "016", "018")
        for i in (1, 2)
    }
    if (
        len(transforms) != 6
        or {(r["case_id"], r["image_id"]) for r in transforms} != expected
    ):
        raise ValueError("UNEXPECTED_INPUT_SET")
    if output.exists():
        raise FileExistsError("OUTPUT_ALREADY_EXISTS")
    rows: list[dict[str, Any]] = []
    for row in transforms:
        case_id, image_id = row["case_id"], row["image_id"]
        case_dir = source_root / case_id
        case = json.loads((case_dir / "case.json").read_text(encoding="utf-8-sig"))
        refs = [r for r in case["post"]["images"] if r["image_id"] == image_id]
        if len(refs) != 1:
            raise ValueError("INPUT_REFERENCE_AMBIGUOUS")
        source = (case_dir / refs[0]["path"]).resolve()
        if not source.is_relative_to(case_dir.resolve()):
            raise ValueError("UNSAFE_SOURCE_PATH")
        payload = source.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        if digest != row["input_sha256"] or digest != refs[0]["sha256"]:
            raise ValueError("FROZEN_INPUT_HASH_MISMATCH")
        released = (
            release_root / "case_overrides" / case_id / "images" / f"{image_id}.png"
        )
        if hashlib.sha256(released.read_bytes()).hexdigest() != row["output_sha256"]:
            raise ValueError("OUTPUT_HASH_MISMATCH")
        with Image.open(source) as original, Image.open(released) as result:
            oriented = ImageOps.exif_transpose(original).convert("RGB")
            result.load()
            if (
                result.mode != "RGB"
                or result.size != oriented.size
                or result.tobytes() != oriented.tobytes()
            ):
                raise ValueError("ORIENTED_RGB_PIXEL_MISMATCH")
        relative = f"inputs/{case_id}/{image_id}{source.suffix.lower()}"
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(payload)
        if source.read_bytes() != payload or destination.read_bytes() != payload:
            raise ValueError("INPUT_CHANGED_DURING_COPY")
        rows.append(
            {
                "case_id": case_id,
                "image_id": image_id,
                "input_sha256": digest,
                "path": relative,
                "size_bytes": len(payload),
                "output_sha256": row["output_sha256"],
                "oriented_rgb_pixels_equal": True,
            }
        )
    manifest = {
        "schema_version": "face_frozen_input_supplement_v1",
        "usage": "private_audit_only_contains_original_sensitive_metadata_not_for_release",
        "formal_new_cases": 0,
        "inputs": rows,
    }
    (output / "input_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--release-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.source_root, args.release_root, args.output)))


if __name__ == "__main__":
    main()
