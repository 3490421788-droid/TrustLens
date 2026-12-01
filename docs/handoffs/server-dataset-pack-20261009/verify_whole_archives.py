"""Verify downloaded dataset ZIPs; optionally extract into new directories."""

import argparse
import hashlib
import json
import shutil
import stat
import zipfile
from pathlib import Path, PurePosixPath


def check_members(archive):
    seen = set()
    for info in archive.infolist():
        name = info.filename
        member = PurePosixPath(name)
        if (
            not name
            or "\\" in name
            or ":" in name
            or member.is_absolute()
            or ".." in member.parts
            or "\x00" in name
            or stat.S_ISLNK(info.external_attr >> 16)
        ):
            raise ValueError(f"Unsafe ZIP member: {name!r}")
        key = str(member).casefold()
        if key in seen:
            raise ValueError(f"Duplicate ZIP member: {name!r}")
        seen.add(key)
    bad = archive.testzip()
    if bad is not None:
        raise ValueError(f"ZIP CRC failure: {bad}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--downloads-root", required=True)
    parser.add_argument(
        "--archive", help="Optional archive kind, e.g. test or shareable"
    )
    parser.add_argument(
        "--extract-root",
        help="Existing empty directory; each selected archive gets a new subdirectory",
    )
    args = parser.parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    if manifest.get("schema_version") != "trustlens.whole_archive_transfer.v1":
        raise ValueError("Unsupported manifest schema")
    rows = manifest["archives"]
    if len(rows) != 7 or len({row["file_name"] for row in rows}) != 7:
        raise ValueError("Expected seven unique shared archives")
    root = Path(args.downloads_root).resolve(strict=True)
    extract_root = (
        Path(args.extract_root).resolve(strict=True) if args.extract_root else None
    )
    if not root.is_dir() or (
        extract_root and (not extract_root.is_dir() or any(extract_root.iterdir()))
    ):
        raise ValueError(
            "Downloads root must be a directory; extraction root must be empty"
        )
    selected = [row for row in rows if not args.archive or row["kind"] == args.archive]
    if not selected:
        raise ValueError("Requested archive kind is absent")
    plans = []
    for row in selected:
        name = row["file_name"]
        if (
            Path(name).name != name
            or "/" in name
            or "\\" in name
            or ":" in name
            or "OWNER-LOCAL" in name
        ):
            raise ValueError("Unsafe or prohibited archive filename")
        path = (root / name).resolve(strict=True)
        if (
            path.parent != root
            or not path.is_file()
            or path.stat().st_size != row["bytes"]
        ):
            raise ValueError(f"Missing or size-mismatched archive: {name}")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != row["sha256"]:
            raise ValueError(f"SHA-256 mismatch: {name}")
        with zipfile.ZipFile(path) as archive:
            if len(archive.infolist()) != row["members"]:
                raise ValueError(f"ZIP member count mismatch: {name}")
            check_members(archive)
        destination = extract_root / row["kind"] if extract_root else None
        if destination is not None:
            if not row["kind"].isalnum() and row["kind"] != "original-evidence":
                raise ValueError("Unsafe archive kind")
            if destination.exists() or destination.parent != extract_root:
                raise ValueError("Refusing to overwrite extraction destination")
        plans.append((row, path, destination))
    # All selected ZIPs verify before creating any extraction directory.
    results = []
    for row, path, destination in plans:
        if destination is not None:
            destination.mkdir(exist_ok=False)
            with zipfile.ZipFile(path) as archive:
                for info in archive.infolist():
                    target = destination.joinpath(*PurePosixPath(info.filename).parts)
                    if info.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                    else:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with archive.open(info) as src, target.open("xb") as dst:
                            shutil.copyfileobj(src, dst, length=1024 * 1024)
        results.append(
            {
                "file_name": row["file_name"],
                "bytes": row["bytes"],
                "sha256": row["sha256"],
                "zip_crc": "PASS",
                "members": row["members"],
                "extracted": destination is not None,
            }
        )
    print(
        json.dumps(
            {
                "verified": True,
                "scope": "actual files under downloads root, not provider metadata",
                "archives": results,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
