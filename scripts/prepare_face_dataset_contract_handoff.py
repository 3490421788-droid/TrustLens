"""Prepare text-only reconstruction evidence; approved images remain in prior private packs."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from scripts.validate_private_face_dataset import expected_plan, inspect_with_snapshot


def prepare(root: Path, sources: list[Path], output: Path) -> None:
    if output.exists():
        raise FileExistsError("OUTPUT_ALREADY_EXISTS")
    _, verified = inspect_with_snapshot(root, expected_plan())
    governance = json.loads(verified.read("governance.json"))
    files = [
        root / name for name in ("manifest.jsonl", "governance.json", "receipt.json")
    ]
    files.extend(
        root / "cases" / row["case_id"] / "case.json"
        for row in governance["case_provenance"]
    )
    files.extend(
        root / "source_cases" / row["case_id"] / "case.json"
        for row in governance["case_provenance"]
    )
    snapshots = {
        path: verified.read(path.relative_to(root).as_posix()) for path in files
    }
    for row in governance["case_provenance"]:
        path = root / "cases" / row["case_id"] / "case.json"
        if hashlib.sha256(snapshots[path]).hexdigest() != row["prepared_case_sha256"]:
            raise ValueError("PREPARED_CASE_CHANGED")
        original = next(
            (
                source / row["case_id"] / "case.json"
                for source in sources
                if (source / row["case_id"] / "case.json").is_file()
            ),
            None,
        )
        if original is None:
            raise ValueError("SOURCE_CASE_MISSING")
        payload = original.read_bytes()
        if hashlib.sha256(payload).hexdigest() != row["source_case_sha256"]:
            raise ValueError("FROZEN_SOURCE_CASE_CHANGED")
        target = output / "source_case_json" / row["case_id"] / "case.json"
        target.parent.mkdir(parents=True)
        with target.open("xb") as stream:
            stream.write(payload)
        if original.read_bytes() != payload:
            raise ValueError("SOURCE_CHANGED_DURING_COPY")
    for source, payload in snapshots.items():
        target = output / "prepared_text" / source.relative_to(root)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(payload)
    verified.assert_unchanged()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--case-root", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.root, args.case_root, args.output)
    print("text_contract_only_images_omitted_reuse_prior_approved_packs")


if __name__ == "__main__":
    main()
