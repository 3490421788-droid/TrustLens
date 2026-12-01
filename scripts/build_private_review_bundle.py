"""Build and split a hash-closed private review ZIP without copying into Git."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import zipfile
from pathlib import Path
from typing import Any

CHUNK_SIZE = 1024 * 1024
ALIAS = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_source(value: str) -> tuple[str, Path]:
    alias, separator, raw_path = value.partition("=")
    if not separator or not ALIAS.fullmatch(alias):
        raise argparse.ArgumentTypeError("source must be SAFE_ALIAS=PATH")
    path = Path(raw_path).resolve()
    if not path.exists():
        raise argparse.ArgumentTypeError(f"source does not exist: {path}")
    return alias, path


def source_files(alias: str, root: Path) -> list[tuple[Path, str]]:
    if root.is_symlink():
        raise ValueError(f"SYMLINK_SOURCE_REJECTED:{root}")
    if root.is_file():
        return [(root, f"payload/{alias}/{root.name}")]
    files: list[tuple[Path, str]] = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"SYMLINK_SOURCE_REJECTED:{path}")
        if path.is_file():
            relative = path.relative_to(root).as_posix()
            files.append((path, f"payload/{alias}/{relative}"))
    return files


def build_bundle(
    *,
    sources: list[tuple[str, Path]],
    output_dir: Path,
    bundle_name: str,
    max_part_bytes: int,
) -> dict[str, Any]:
    if not ALIAS.fullmatch(bundle_name):
        raise ValueError("BUNDLE_NAME_UNSAFE")
    if output_dir.exists():
        raise FileExistsError(f"OUTPUT_ALREADY_EXISTS:{output_dir}")
    if max_part_bytes <= 0:
        raise ValueError("MAX_PART_BYTES_MUST_BE_POSITIVE")
    aliases = [alias for alias, _ in sources]
    if len(aliases) != len(set(aliases)):
        raise ValueError("SOURCE_ALIAS_DUPLICATE")
    output_dir.mkdir(parents=True)
    zip_path = output_dir / f"{bundle_name}.zip"
    managed: dict[str, dict[str, Any]] = {}
    with zipfile.ZipFile(
        zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
    ) as archive:
        archive_paths: set[str] = set()
        for alias, root in sources:
            for path, archive_path in source_files(alias, root):
                if archive_path in archive_paths:
                    raise ValueError(f"ARCHIVE_PATH_DUPLICATE:{archive_path}")
                archive_paths.add(archive_path)
                before = path.stat()
                before_hash = file_hash(path)
                archive.write(path, archive_path)
                after = path.stat()
                after_hash = file_hash(path)
                if (
                    before.st_size != after.st_size
                    or before.st_mtime_ns != after.st_mtime_ns
                    or before_hash != after_hash
                ):
                    raise RuntimeError(f"SOURCE_CHANGED_DURING_BUILD:{path}")
                managed[archive_path] = {
                    "size_bytes": before.st_size,
                    "sha256": before_hash,
                }
        receipt = {
            "schema_version": "private_review_bundle_receipt_v1",
            "bundle_name": bundle_name,
            "files": managed,
            "managed_file_count": len(managed),
            "contains_private_payload": True,
        }
        archive.writestr(
            "receipt.json",
            json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
        )
    with zipfile.ZipFile(zip_path) as archive:
        bad_member = archive.testzip()
        if bad_member is not None:
            raise RuntimeError(f"ZIP_CRC_FAILED:{bad_member}")

    zip_size = zip_path.stat().st_size
    zip_sha = file_hash(zip_path)
    parts: list[dict[str, Any]] = []
    if zip_size > max_part_bytes:
        with zip_path.open("rb") as stream:
            index = 1
            while chunk := stream.read(max_part_bytes):
                part_path = output_dir / f"{bundle_name}.zip.part{index:03d}"
                with part_path.open("xb") as part:
                    part.write(chunk)
                parts.append(
                    {
                        "name": part_path.name,
                        "size_bytes": part_path.stat().st_size,
                        "sha256": file_hash(part_path),
                    }
                )
                index += 1
        zip_path.unlink()
    else:
        parts.append(
            {"name": zip_path.name, "size_bytes": zip_size, "sha256": zip_sha}
        )

    manifest = {
        "schema_version": "private_review_bundle_parts_v1",
        "bundle_name": bundle_name,
        "zip_name": f"{bundle_name}.zip",
        "zip_size_bytes": zip_size,
        "zip_sha256": zip_sha,
        "part_size_limit_bytes": max_part_bytes,
        "parts": parts,
        "managed_file_count": len(managed),
        "zip_crc": "passed",
    }
    manifest_path = output_dir / "parts_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    script = output_dir / "reassemble_review_package.ps1"
    script.write_text(
        "param([string]$OutputPath = \"" + bundle_name + ".zip\")\n"
        "$ErrorActionPreference = 'Stop'\n"
        "$manifest = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'parts_manifest.json') -Raw | ConvertFrom-Json\n"
        "$target = Join-Path $PSScriptRoot $OutputPath\n"
        "$out = [System.IO.File]::Open($target, [System.IO.FileMode]::CreateNew)\n"
        "try { foreach ($part in $manifest.parts) { $bytes = [System.IO.File]::ReadAllBytes((Join-Path $PSScriptRoot $part.name)); $out.Write($bytes, 0, $bytes.Length) } } finally { $out.Dispose() }\n"
        "$actual = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()\n"
        "if ($actual -ne $manifest.zip_sha256) { throw \"ZIP_SHA256_MISMATCH:$actual\" }\n"
        "Write-Output \"verified $target $actual\"\n",
        encoding="utf-8-sig",
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", action="append", type=parse_source, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--bundle-name", required=True)
    parser.add_argument("--max-part-mib", type=int, default=32)
    args = parser.parse_args()
    result = build_bundle(
        sources=args.source,
        output_dir=args.output_dir,
        bundle_name=args.bundle_name,
        max_part_bytes=args.max_part_mib * CHUNK_SIZE,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return os.EX_OK


if __name__ == "__main__":
    raise SystemExit(main())
