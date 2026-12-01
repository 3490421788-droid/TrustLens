"""Record original backup to manual edit provenance, without editing/restoring images."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(private: Path, binding: Path, edits: Path) -> dict:
    private = private.resolve()
    for path in (binding, edits):
        if not path.resolve().is_relative_to(private):
            raise ValueError("PATH_MUST_BE_PRIVATE")
    document = json.loads(binding.read_text(encoding="utf-8"))
    backups: dict[str, list[Path]] = {}
    for path in (private / "b_data_60/organized_review_2026-08-29").rglob("*.jpg"):
        backups.setdefault(path.name, []).append(path)
    rows = []
    for group in document["groups"]:
        if group["privacy_decision"] != "redact":
            continue
        for image in group["images"]:
            name = Path(image["display_path"]).name
            originals = [
                path
                for path in backups.get(name, [])
                if path.resolve().is_relative_to(private)
                and sha(path) == image["display_sha256"]
            ]
            if not originals:
                raise ValueError("VERIFIED_ORIGINAL_BACKUP_MISSING")
            manual = (edits / group["source_group"] / name).resolve()
            if not manual.is_relative_to(edits.resolve()):
                raise ValueError("MANUAL_PATH_ESCAPE")
            manual_sha = sha(manual)
            rows.append(
                {
                    "source_group": group["source_group"],
                    "image_number": image["number"],
                    "original_backup_path": str(min(originals)),
                    "original_sha256": image["display_sha256"],
                    "manual_path": str(manual),
                    "manual_sha256": manual_sha,
                    "bytes_changed": manual_sha != image["display_sha256"],
                    "requested_scope_verbatim": group["user_scope_verbatim"],
                    "method": "user_manual_edit_or_unchanged_copy",
                    "exact_edit_parameters": None,
                    "pixel_identity_verified": False,
                }
            )
    return {
        "schema_version": "manual_face_provenance_v1",
        "binding_sha256": sha(binding),
        "formal_admission": False,
        "residual_acceptance": {
            "status": "user_accepted_not_independent_clearance",
            "user_statement": "这些不影响",
            "scope": "seven_flagged_images_in_visual_check_2026-09-13",
            "flagged_file_numbers": [15681, 15690, 15691, 15692, 15693, 15703, 15706],
            "visual_findings_withdrawn": False,
        },
        "counts": {
            "images": len(rows),
            "changed": sum(row["bytes_changed"] for row in rows),
        },
        "images": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", required=True, type=Path)
    parser.add_argument("--binding", required=True, type=Path)
    parser.add_argument("--edits", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(args.private_root.resolve()):
        raise ValueError("OUTPUT_MUST_BE_PRIVATE")
    result = prepare(args.private_root, args.binding, args.edits)
    args.output.mkdir(parents=True, exist_ok=False)
    raw = json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8")
    (args.output / "provenance.json").write_bytes(raw)
    print(
        json.dumps(
            {"counts": result["counts"], "sha256": hashlib.sha256(raw).hexdigest()}
        )
    )


if __name__ == "__main__":
    main()
