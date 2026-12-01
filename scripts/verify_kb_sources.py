"""Verify the complete page -> raw file -> normalized snapshot KB chain."""

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.kb.builder import sha256_file
from src.kb.contracts import KBSource


def verify_file(
    path: Path, expected_hash: str, expected_size: int | None, label: str
) -> None:
    if not path.is_file():
        raise ValueError(f"{label}_MISSING: {path}")
    if expected_size is not None and path.stat().st_size != expected_size:
        raise ValueError(f"{label}_SIZE_MISMATCH: {path}")
    if sha256_file(path) != expected_hash:
        raise ValueError(f"{label}_HASH_MISMATCH: {path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kb-root", type=Path, default=Path("data/kb"))
    args = parser.parse_args()
    sources = [
        KBSource.model_validate(json.loads(line))
        for line in (args.kb_root / "source_catalog.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    page_count = 0
    for source in sources:
        verify_file(
            args.kb_root / source.raw_path,
            source.raw_sha256,
            source.raw_size_bytes,
            "RAW_SOURCE",
        )
        verify_file(
            args.kb_root / source.local_path,
            source.source_sha256,
            None,
            "NORMALIZED_SOURCE",
        )
        if source.source_page_path is not None:
            verify_file(
                args.kb_root / source.source_page_path,
                source.source_page_sha256 or "",
                source.source_page_size_bytes or 0,
                "SOURCE_PAGE",
            )
            page_count += 1
    print(
        f"sources={len(sources)} source_pages={page_count} raw_verified={len(sources)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
