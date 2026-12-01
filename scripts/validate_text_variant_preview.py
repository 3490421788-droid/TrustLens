"""Validate every byte-bound, non-admitted synthetic text preview record."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.build_text_variant_preview import build_preview, sha256


def validate_preview(data_root: Path, output_dir: Path) -> dict[str, object]:
    manifest = output_dir / "manifest.jsonl"
    if not manifest.is_file():
        return {"status": "failed", "errors": ["MANIFEST_MISSING"]}
    try:
        rows = [
            json.loads(line)
            for line in manifest.read_text(encoding="utf-8").splitlines()
        ]
        expected = build_preview(data_root)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {"status": "failed", "errors": [type(exc).__name__]}
    errors: list[str] = []
    if len(rows) != len(expected):
        errors.append("RECORD_COUNT_MISMATCH")
    if [row.get("variant_id") for row in rows] != [
        row["variant_id"] for row in expected
    ]:
        errors.append("VARIANT_ORDER_OR_ID_MISMATCH")
    if rows != expected:
        errors.append("SOURCE_OR_TRANSFORM_MISMATCH")
    if any(
        row.get("formal_admission") is not False
        or row.get("split") != "unassigned_preview"
        or row.get("label_inheritance") != "not_approved"
        for row in rows
    ):
        errors.append("PREVIEW_BOUNDARY_MISMATCH")
    if {path.name for path in output_dir.iterdir()} != {"manifest.jsonl"}:
        errors.append("EXTRA_OUTPUT_MEMBER")
    return {
        "status": "passed" if not errors else "failed",
        "record_count": len(rows),
        "manifest_sha256": sha256(manifest.read_bytes()),
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = validate_preview(args.data_root.resolve(), args.output_dir.resolve())
    print(json.dumps(report, ensure_ascii=True, sort_keys=True))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
