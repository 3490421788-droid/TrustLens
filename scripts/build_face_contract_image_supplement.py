"""Package A's 18 missing approved images from the validated immutable snapshot."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any

from scripts.face_dataset_anchors import canonical_case
from scripts.validate_private_face_dataset import expected_plan, inspect_with_snapshot

MISSING_CASES = tuple(
    f"case_candidate_real_{number:03d}"
    for number in (12, 16, 18, 19, 21, 22, 23, 24, 25)
)


def build(root: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError("OUTPUT_ALREADY_EXISTS")
    _, snapshot = inspect_with_snapshot(root, expected_plan())
    members: dict[str, bytes] = {}
    rows = []
    for case_id in MISSING_CASES:
        case, _, _ = canonical_case(snapshot.read(f"source_cases/{case_id}/case.json"))
        if len(case.post.images) != 2:
            raise ValueError("SUPPLEMENT_IMAGE_SET_CHANGED")
        for image in case.post.images:
            name = f"cases/{case_id}/{image.path}"
            members[name] = snapshot.read(name)
            rows.append(
                {
                    "case_id": case_id,
                    "image_id": image.image_id,
                    "path": name,
                    "sha256": image.sha256,
                }
            )
    members["image_index.json"] = (json.dumps(rows, indent=2) + "\n").encode("utf-8")
    receipt = {
        "schema_version": "face_contract_image_supplement_v1",
        "image_count": 18,
        "case_count": 9,
        "purpose": "approved_frozen_bytes_for_A_reconstruction_only_no_new_admission",
        "files": {
            name: {
                "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
            for name, payload in members.items()
        },
    }
    output.mkdir(parents=True)
    archive_path = output / "a_face_contract_missing_images_2026-09-14_v1.zip"
    with zipfile.ZipFile(
        archive_path, "x", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
        archive.writestr("receipt.json", json.dumps(receipt, indent=2) + "\n")
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != 20:
            raise ValueError("SUPPLEMENT_ZIP_INVALID")
        for name, payload in members.items():
            if archive.read(name) != payload:
                raise ValueError("SUPPLEMENT_MEMBER_CHANGED")
    snapshot.assert_unchanged()
    zip_payload = archive_path.read_bytes()
    parts = []
    limit = 16 * 1024 * 1024
    for offset in range(0, len(zip_payload), limit):
        part = output / f"{archive_path.name}.part{len(parts) + 1:03d}"
        payload = zip_payload[offset : offset + limit]
        with part.open("xb") as stream:
            stream.write(payload)
        parts.append(
            {
                "name": part.name,
                "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        )
    result = {
        "zip_name": archive_path.name,
        "zip_size_bytes": len(zip_payload),
        "zip_sha256": hashlib.sha256(zip_payload).hexdigest(),
        "parts": parts,
        "image_count": 18,
        "case_count": 9,
        "zip_crc": "passed",
        "formal_new_cases": 0,
    }
    with (output / "parts_manifest.json").open(
        "x", encoding="utf-8", newline="\n"
    ) as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.root, args.output)))


if __name__ == "__main__":
    main()
