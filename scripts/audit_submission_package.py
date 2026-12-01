"""Independently audit a prepared TrustLens test-dataset ZIP."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.demo.submission_audit import build_submission_archive_audit


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip_path", type=Path)
    parser.add_argument("--expected-sample-count", type=int)
    parser.add_argument(
        "--approved-license",
        action="append",
        default=[],
        help="additional exact license_or_permission value approved for this package",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        report = build_submission_archive_audit(
            args.zip_path,
            expected_sample_count=args.expected_sample_count,
            approved_licenses=set(args.approved_license),
        )
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        report = {"status": "failed", "errors": [str(exc)]}
    rendered = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(rendered, end="")
    else:
        output = args.output.resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_suffix(f"{output.suffix}.tmp")
        temporary.write_text(rendered, encoding="utf-8")
        temporary.replace(output)
        print(output)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
