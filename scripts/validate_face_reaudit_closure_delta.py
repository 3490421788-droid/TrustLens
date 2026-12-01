"""Validate a five-Case private face re-audit closure delta."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

from PIL import Image

EXPECTED_CASES = {
    "case_candidate_real_009",
    "case_candidate_real_013",
    "case_candidate_real_017",
    "case_candidate_real_020",
    "case_candidate_real_026",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def safe_relative(value: str) -> bool:
    path = PurePosixPath(value)
    return not path.is_absolute() and ".." not in path.parts and "\\" not in value


def validate(root: Path) -> dict[str, int | str]:
    index = load(root / "admission_delta_index.json")
    receipt = load(root / "receipt.json")
    case_ids = {row["case_id"] for row in index["cases"]}
    if (
        case_ids != EXPECTED_CASES
        or index["case_count"] != 5
        or index["image_count"] != 10
    ):
        raise ValueError("EXPECTED_5_CASES_AND_10_IMAGES")
    if (
        index["formal_admission"]
        or index["split_frozen"]
        or not index["independent_review_pending"]
    ):
        raise ValueError("REVIEW_BOUNDARY_INVALID")

    actual_files = {
        path.relative_to(root).as_posix(): path
        for path in root.rglob("*")
        if path.is_file() and path.name != "receipt.json"
    }
    if set(receipt["files"]) != set(actual_files):
        raise ValueError("RECEIPT_FILE_SET_MISMATCH")
    for rel, path in actual_files.items():
        row = receipt["files"][rel]
        if row["sha256"] != sha256(path) or row["size_bytes"] != path.stat().st_size:
            raise ValueError(f"RECEIPT_MISMATCH:{rel}")

    image_count = 0
    for item in index["cases"]:
        case_path = root / item["case_path"]
        if (
            not safe_relative(item["case_path"])
            or sha256(case_path) != item["case_sha256"]
        ):
            raise ValueError(f"CASE_INDEX_MISMATCH:{item['case_id']}")
        case = load(case_path)
        chain = load(case_path.with_name("source_confirmation_transform.json"))
        transforms = {row["image_id"]: row for row in chain["transforms"]}
        if chain["case_id"] != item["case_id"] or chain["independent_visual_clearance"]:
            raise ValueError(f"CHAIN_BOUNDARY_INVALID:{item['case_id']}")
        for image_ref in case["post"]["images"]:
            rel = image_ref["path"]
            if not safe_relative(rel):
                raise ValueError(f"UNSAFE_IMAGE_PATH:{rel}")
            image_path = case_path.parent / rel
            if sha256(image_path) != image_ref["sha256"]:
                raise ValueError(f"CASE_IMAGE_HASH_MISMATCH:{image_path}")
            transform = transforms[image_ref["image_id"]]
            if transform["clean_release"]["sha256"] != image_ref["sha256"]:
                raise ValueError(f"CHAIN_RELEASE_HASH_MISMATCH:{image_path}")
            for field in (
                "verified_original_sha256",
                "previous_release_sha256",
                "user_overwrite_sha256",
            ):
                if len(transform[field]) != 64:
                    raise ValueError(f"CHAIN_HASH_INVALID:{field}:{image_path}")
            with Image.open(image_path) as image:
                image.load()
                forbidden = {"exif", "xmp", "icc_profile"}.intersection(image.info)
                if (
                    image.format != "PNG"
                    or image.mode != "RGB"
                    or forbidden
                    or getattr(image, "text", {})
                ):
                    raise ValueError(f"IMAGE_METADATA_INVALID:{image_path}")
            image_count += 1
    return {
        "status": "passed",
        "case_count": len(case_ids),
        "image_count": image_count,
        "file_count": len(actual_files),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    result = validate(parser.parse_args().root)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
