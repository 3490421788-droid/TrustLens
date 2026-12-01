"""Build and verify the private, deterministic KB raw evidence package."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path, PurePosixPath
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.kb.builder import sha256_file
from src.kb.contracts import KBSource

FIXED_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
PACKAGE_MEMBERS = {"README.md", "raw_manifest.jsonl", "MANIFEST_SHA256.txt"}


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise ValueError(f"MANIFEST_MISSING: {path}")
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _safe_relative_path(value: str, label: str) -> PurePosixPath:
    path = PurePosixPath(value.replace("\\", "/"))
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError(f"{label}_UNSAFE_PATH: {value}")
    return path


def _verify_file(
    path: Path, expected_hash: str, expected_size: int, label: str
) -> None:
    if not path.is_file():
        raise ValueError(f"{label}_MISSING: {path}")
    if path.stat().st_size != expected_size:
        raise ValueError(f"{label}_SIZE_MISMATCH: {path}")
    if sha256_file(path) != expected_hash:
        raise ValueError(f"{label}_HASH_MISMATCH: {path}")


def _resolve_under(root: Path, relative_path: PurePosixPath, label: str) -> Path:
    resolved_root = root.resolve()
    candidate = resolved_root.joinpath(*relative_path.parts).resolve(strict=False)
    try:
        candidate.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError(f"{label}_OUTSIDE_ROOT: {relative_path}") from error
    return candidate


def _json_line(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def collect_payload(
    repo_root: Path, kb_root: Path, evidence_manifest: Path
) -> tuple[list[dict[str, Any]], dict[str, Path]]:
    sources = [
        KBSource.model_validate(item)
        for item in _load_jsonl(kb_root / "source_catalog.jsonl")
    ]
    if len({source.document_id for source in sources}) != len(sources):
        raise ValueError("DUPLICATE_SOURCE_ID")
    source_ids = {source.document_id for source in sources}

    records: dict[str, dict[str, Any]] = {}
    files: dict[str, Path] = {}
    document_ids: defaultdict[str, set[str]] = defaultdict(set)
    roles: defaultdict[str, set[str]] = defaultdict(set)

    def register_catalog_file(
        document_id: str,
        relative_path: str,
        expected_hash: str,
        expected_size: int,
        role: str,
    ) -> None:
        source_path = _safe_relative_path(relative_path, "CATALOG")
        if not source_path.parts or source_path.parts[0] != "raw":
            raise ValueError(f"CATALOG_OUTSIDE_RAW_ROOT: {relative_path}")
        archive_path = PurePosixPath(*source_path.parts[1:]).as_posix()
        absolute_path = _resolve_under(kb_root, source_path, "CATALOG")
        _verify_file(absolute_path, expected_hash, expected_size, "RAW_SOURCE")
        previous = records.get(archive_path)
        identity = {"sha256": expected_hash, "size_bytes": expected_size}
        if previous is not None and any(
            previous[key] != value for key, value in identity.items()
        ):
            raise ValueError(f"ARCHIVE_PATH_CONFLICT: {archive_path}")
        records[archive_path] = {"archive_path": archive_path, **identity}
        files[archive_path] = absolute_path
        document_ids[archive_path].add(document_id)
        roles[archive_path].add(role)

    for source in sources:
        register_catalog_file(
            source.document_id,
            source.raw_path,
            source.raw_sha256,
            source.raw_size_bytes,
            "raw_source",
        )
        if source.source_page_path is not None:
            register_catalog_file(
                source.document_id,
                source.source_page_path,
                source.source_page_sha256 or "",
                source.source_page_size_bytes or 0,
                "source_page",
            )

    for item in _load_jsonl(evidence_manifest):
        required = {
            "archive_path",
            "document_id",
            "path",
            "sha256",
            "size_bytes",
            "source_url",
            "captured_at",
            "note",
        }
        if set(item) != required:
            raise ValueError("EVIDENCE_MANIFEST_FIELDS_INVALID")
        if item["document_id"] not in source_ids:
            raise ValueError(f"EVIDENCE_UNKNOWN_SOURCE: {item['document_id']}")
        archive_path = _safe_relative_path(item["archive_path"], "EVIDENCE").as_posix()
        if not archive_path.startswith("evidence/"):
            raise ValueError(f"EVIDENCE_ARCHIVE_PATH_INVALID: {archive_path}")
        if archive_path in records:
            raise ValueError(f"ARCHIVE_PATH_CONFLICT: {archive_path}")
        source_path = _safe_relative_path(item["path"], "EVIDENCE")
        absolute_path = _resolve_under(repo_root, source_path, "EVIDENCE")
        _verify_file(absolute_path, item["sha256"], item["size_bytes"], "PAGE_EVIDENCE")
        records[archive_path] = {
            "archive_path": archive_path,
            "captured_at": item["captured_at"],
            "document_ids": [item["document_id"]],
            "note": item["note"],
            "roles": ["page_evidence"],
            "sha256": item["sha256"],
            "size_bytes": item["size_bytes"],
            "source_url": item["source_url"],
        }
        files[archive_path] = absolute_path

    for archive_path, record in records.items():
        if "document_ids" not in record:
            record["document_ids"] = sorted(document_ids[archive_path])
            record["roles"] = sorted(roles[archive_path])
    return [records[key] for key in sorted(records)], files


def _package_readme(payload_count: int) -> bytes:
    text = f"""# TrustLens KB 私有原始证据包

本包仅供团队内部跨机复现 A-KB-01，不进入 Git、Git LFS、PR 或比赛公开源码包。
包内共有 {payload_count} 个经冻结哈希校验的原始文件或页面证据。

验证步骤：

1. 先核对 ZIP 外部 `.sha256` 文件；
2. 读取 `raw_manifest.jsonl`，逐项核对包内大小和 SHA-256；
3. 将 `government_pages/` 和 `official_files/` 放入 `data/kb/raw/`；
4. 页面截图保留在 `evidence/`，不参与正文标准化；
5. 运行 `scripts/verify_kb_sources.py`、`scripts/normalize_kb_sources.py` 和 `scripts/build_kb.py`。

第三方政府网页及附件仅用于团队内部核验和最小必要引用；正式比赛交付前仍需复核网站声明和赛事许可边界。
"""
    return text.encode("utf-8")


def _write_member(archive: zipfile.ZipFile, name: str, data: bytes) -> None:
    info = zipfile.ZipInfo(name, FIXED_ZIP_TIME)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    info.compress_type = zipfile.ZIP_STORED
    archive.writestr(info, data)


def build_package(
    repo_root: Path,
    kb_root: Path,
    evidence_manifest: Path,
    output: Path,
) -> str:
    records, files = collect_payload(repo_root, kb_root, evidence_manifest)
    manifest_bytes = (
        "\n".join(_json_line(record) for record in records) + "\n"
    ).encode("utf-8")
    manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=output.parent, prefix=f".{output.name}.", suffix=".tmp", delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
        with zipfile.ZipFile(temporary_path, "w") as archive:
            _write_member(archive, "README.md", _package_readme(len(records)))
            _write_member(archive, "raw_manifest.jsonl", manifest_bytes)
            _write_member(
                archive, "MANIFEST_SHA256.txt", f"{manifest_hash}\n".encode("ascii")
            )
            for archive_path in sorted(files):
                _write_member(archive, archive_path, files[archive_path].read_bytes())
        os.replace(temporary_path, output)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    package_hash = sha256_file(output)
    output.with_suffix(".sha256").write_text(
        f"{package_hash}  {output.name}\n", encoding="ascii", newline="\n"
    )
    verify_package(output)
    return package_hash


def verify_package(package: Path) -> int:
    with zipfile.ZipFile(package) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("DUPLICATE_ARCHIVE_MEMBER")
        manifest_bytes = archive.read("raw_manifest.jsonl")
        expected_manifest_hash = (
            archive.read("MANIFEST_SHA256.txt").decode("ascii").strip()
        )
        if hashlib.sha256(manifest_bytes).hexdigest() != expected_manifest_hash:
            raise ValueError("PACKAGE_MANIFEST_HASH_MISMATCH")
        records = [
            json.loads(line)
            for line in manifest_bytes.decode("utf-8").splitlines()
            if line.strip()
        ]
        expected_names = PACKAGE_MEMBERS | {item["archive_path"] for item in records}
        if set(names) != expected_names:
            raise ValueError("PACKAGE_MEMBER_SET_MISMATCH")
        for item in records:
            data = archive.read(item["archive_path"])
            if len(data) != item["size_bytes"]:
                raise ValueError(f"PACKAGE_SIZE_MISMATCH: {item['archive_path']}")
            if hashlib.sha256(data).hexdigest() != item["sha256"]:
                raise ValueError(f"PACKAGE_HASH_MISMATCH: {item['archive_path']}")
    return len(records)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--kb-root", type=Path, default=Path("data/kb"))
    parser.add_argument(
        "--evidence-manifest",
        type=Path,
        default=Path("docs/evidence/a-kb-01/evidence_manifest.jsonl"),
    )
    parser.add_argument(
        "--output", type=Path, default=Path("artifacts/trustlens-kb-raw-v1.zip")
    )
    args = parser.parse_args()
    package_hash = build_package(
        args.repo_root.resolve(),
        args.kb_root.resolve(),
        args.evidence_manifest.resolve(),
        args.output.resolve(),
    )
    count = verify_package(args.output.resolve())
    print(f"package={args.output} files={count} sha256={package_hash}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
