"""Standard-library reader for a relative-path server dataset manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

SPLITS = {"train", "validation", "test", "blind_test", "unsplit", "reference"}
EVALUATION_SPLITS = {"train", "validation", "test", "blind_test"}
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SCHEMA = "trustlens.server_dataset.sample.v1"
LABEL_STATUSES = {
    "reviewed",
    "weak",
    "indeterminate",
    "unlabeled",
    "proposed",
    "not_applicable",
}
USE_CATEGORIES = {
    "supervised_train",
    "evaluation_eligible",
    "pipeline_smoke",
    "reference",
    "unlabeled",
    "quarantined",
}


class ManifestError(ValueError):
    """A manifest or package member failed validation."""


def member_path(root, relative):
    """Resolve a package-relative POSIX file without following package symlinks."""
    if (
        type(relative) is not str
        or not relative
        or "\\" in relative
        or ":" in relative
        or relative.startswith("/")
        or any(part in {"", ".", ".."} for part in relative.split("/"))
        or any(ord(c) < 32 or ord(c) == 127 for c in relative)
    ):
        raise ManifestError("INVALID_RELATIVE_PATH")
    base = Path(root).resolve(strict=True)
    current = base
    for part in PurePosixPath(relative).parts:
        current = current / part
        if current.is_symlink() or (
            current.exists()
            and getattr(current.lstat(), "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        ):
            raise ManifestError("LINK_MEMBER_FORBIDDEN")
    if not current.resolve().is_relative_to(base):
        raise ManifestError("PATH_OUTSIDE_ROOT")
    return current


def file_identity(path):
    digest, size = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def _not_available(asset):
    return asset.get("not_available", False) is True or asset["decode_status"] in {
        "not_available",
        "missing",
        "lfs_pointer",
        "unavailable",
        "decoder_unavailable",
    }


def format_problem(path, media_type):
    with path.open("rb") as stream:
        head = stream.read(512)
    if head.startswith(b"version https://git-lfs.github.com/spec/v1"):
        return "LFS_POINTER_NOT_IMAGE"
    bmff = head[4:8] == b"ftyp" and any(
        head[pos : pos + 4] in {b"avif", b"avis", b"heic", b"heix", b"mif1", b"msf1"}
        for pos in (8, *range(16, min(len(head), 64), 4))
    )
    checks = {
        "image/png": head.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/jpeg": head.startswith(b"\xff\xd8\xff"),
        "image/gif": head.startswith((b"GIF87a", b"GIF89a")),
        "image/webp": head.startswith(b"RIFF") and head[8:12] == b"WEBP",
        "image/bmp": head.startswith(b"BM"),
        "image/tiff": head.startswith((b"II*\x00", b"MM\x00*")),
        "image/avif": bmff,
        "image/heic": bmff,
        "image/heif": bmff,
    }
    if media_type in checks and not checks[media_type]:
        return "IMAGE_MAGIC_MISMATCH"
    return None


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ManifestError("DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _nonfinite(value):
    raise ManifestError("NONFINITE_JSON")


def read_rows(root, manifest):
    """Read JSONL incrementally, retaining metadata only, never asset contents."""
    path = member_path(root, manifest)
    with path.open("rb") as stream:
        for number, raw in enumerate(stream, 1):
            if not raw.strip():
                raise ManifestError(f"EMPTY_MANIFEST_LINE:{number}")
            try:
                row = json.loads(
                    raw.decode("utf-8"),
                    object_pairs_hook=_pairs,
                    parse_constant=_nonfinite,
                )
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ManifestError(f"INVALID_JSON_LINE:{number}") from exc
            if type(row) is not dict:
                raise ManifestError(f"ROW_OBJECT_REQUIRED:{number}")
            yield row


def _strings(value):
    return type(value) is list and all(type(x) is str and x for x in value)


def check_schema(row):
    required = {
        "schema_version",
        "sample_id",
        "task",
        "split",
        "group_id",
        "parent_ids",
        "assets",
        "source",
        "labels",
        "use",
        "admission",
        "split_evidence",
    }
    if not required <= row.keys() or row["schema_version"] != SCHEMA:
        raise ManifestError("SCHEMA_REQUIRED_FIELDS")
    if any(
        type(row[k]) is not str or not row[k] for k in ("sample_id", "task", "group_id")
    ):
        raise ManifestError("ROW_IDENTIFIERS_INVALID")
    if type(row["split"]) is not str or row["split"] not in SPLITS:
        raise ManifestError("SPLIT_INVALID")
    if not _strings(row["parent_ids"]) or not _strings(row.get("group_ids", [])):
        raise ManifestError("GROUP_PARENT_IDS_INVALID")
    if type(row["assets"]) is not list or (
        not row["assets"]
        and (
            type(row["use"]) is not dict
            or row["use"].get("category") not in {"quarantined", "reference"}
            or row.get("ready") is not False
        )
    ):
        raise ManifestError("ASSETS_REQUIRED")
    paths = set()
    for asset in row["assets"]:
        if (
            type(asset) is not dict
            or not {"path", "bytes", "sha256", "role", "media_type", "decode_status"}
            <= asset.keys()
        ):
            raise ManifestError("ASSET_FIELDS_REQUIRED")
        if type(asset["path"]) is not str or asset["path"] in paths:
            raise ManifestError("ASSET_PATH_DUPLICATE_OR_INVALID")
        paths.add(asset["path"])
        if type(asset["bytes"]) is not int or asset["bytes"] < 0:
            raise ManifestError("ASSET_SIZE_INVALID")
        if "not_available" in asset and type(asset["not_available"]) is not bool:
            raise ManifestError("ASSET_AVAILABILITY_INVALID")
        if type(asset["sha256"]) is not str or not SHA256.fullmatch(asset["sha256"]):
            raise ManifestError("ASSET_SHA_INVALID")
        if type(asset["role"]) is not str or asset["role"] not in {
            "input",
            "annotation",
            "reference",
        }:
            raise ManifestError("ASSET_ROLE_INVALID")
        if any(
            type(asset[k]) is not str or not asset[k]
            for k in ("media_type", "decode_status")
        ):
            raise ManifestError("ASSET_STATUS_INVALID")
    source, labels, use, admission, split = (
        row[k] for k in ("source", "labels", "use", "admission", "split_evidence")
    )
    if type(source) is not dict or any(
        type(source.get(k)) is not str or not source[k]
        for k in ("dataset", "original_id", "origin")
    ):
        raise ManifestError("SOURCE_INVALID")
    if not _strings(source.get("evidence_paths", [])):
        raise ManifestError("SOURCE_EVIDENCE_INVALID")
    if type(labels) is not dict:
        raise ManifestError("LABELS_INVALID")
    for dimension, label in labels.items():
        if (
            not dimension
            or type(label) is not dict
            or "value" not in label
            or type(label.get("status")) is not str
            or label["status"] not in LABEL_STATUSES
            or type(label.get("kind")) is not str
            or label["kind"]
            not in {"factual_truth", "manipulation_provenance", "claim_type", "other"}
            or not _strings(label.get("evidence"))
        ):
            raise ManifestError("LABEL_STATUS_INVALID")
    if (
        type(use) is not dict
        or type(use.get("category")) is not str
        or use["category"] not in USE_CATEGORIES
        or not _strings(use.get("allowed_tasks"))
        or not _strings(use.get("notes"))
    ):
        raise ManifestError("USE_INVALID")
    if type(admission) is not dict or any(
        type(admission.get(k)) is not str or not admission[k]
        for k in ("state", "basis")
    ):
        raise ManifestError("ADMISSION_INVALID")
    if (
        type(split) is not dict
        or "original_split" not in split
        or type(split["original_split"]) not in {str, type(None)}
        or type(split.get("frozen")) is not bool
        or not _strings(split.get("evidence"))
    ):
        raise ManifestError("SPLIT_EVIDENCE_INVALID")


def validate_manifest(root, manifest="manifest.jsonl"):
    """Validate bytes and split relationships; keep metadata, stream file hashes.

    Quarantined rows remain visible: known conflicts are warnings unless two
    non-quarantined rows conflict. No use/label is promoted by this validator.
    """
    errors, warnings, rows, identities = [], [], [], {}
    counts = Counter()

    def issue(code, row=None, **extra):
        return {
            "code": code,
            **({"sample_id": row["sample_id"], "task": row["task"]} if row else {}),
            **extra,
        }

    try:
        for line, row in enumerate(read_rows(root, manifest), 1):
            try:
                check_schema(row)
            except ManifestError as exc:
                errors.append({"code": str(exc), "line": line})
                continue
            rows.append(row)
            if not row["assets"]:
                warnings.append(issue("ASSETS_EMPTY_NOT_READY", row, ready=False))
            counts[(row["task"], row["split"])] += 1
            for asset in row["assets"]:
                if _not_available(asset):
                    warnings.append(
                        issue("ASSET_NOT_READY", row, path=asset["path"], ready=False)
                    )
                try:
                    path = member_path(root, asset["path"])
                    if not path.is_file():
                        raise ManifestError("ASSET_MISSING")
                    if asset["path"] not in identities:
                        identities[asset["path"]] = file_identity(path)
                    size, sha = identities[asset["path"]]
                    if size != asset["bytes"]:
                        raise ManifestError("ASSET_SIZE_MISMATCH")
                    if sha != asset["sha256"]:
                        raise ManifestError("ASSET_SHA_MISMATCH")
                    problem = format_problem(path, asset["media_type"])
                    if problem:
                        if _not_available(asset):
                            warnings.append(
                                issue(problem, row, path=asset["path"], ready=False)
                            )
                        else:
                            raise ManifestError(problem)
                except (ManifestError, OSError) as exc:
                    code = (
                        str(exc) if isinstance(exc, ManifestError) else "ASSET_IO_ERROR"
                    )
                    record = issue(code, row, path=asset["path"])
                    if code == "ASSET_MISSING" and _not_available(asset):
                        record["ready"] = False
                        warnings.append(record)
                    else:
                        errors.append(record)
    except (ManifestError, OSError) as exc:
        errors.append(
            {
                "code": str(exc)
                if isinstance(exc, ManifestError)
                else "MANIFEST_IO_ERROR"
            }
        )
    if not rows and not errors:
        errors.append({"code": "EMPTY_MANIFEST"})
    by_id, parent = {}, {}

    def find(node):
        parent.setdefault(node, node)
        trail = []
        while parent[node] != node:
            trail.append(node)
            node = parent[node]
        for old in trail:
            parent[old] = node
        return node

    def union(left, right):
        parent[find(left)] = find(right)

    for row in rows:
        key = (row["task"], row["sample_id"])
        if key in by_id:
            errors.append(issue("DUPLICATE_SAMPLE_ID", row))
        by_id[key] = row
        node = (*key, "sample")
        for group in {row["group_id"], *row.get("group_ids", [])}:
            union(node, (row["task"], group, "group"))
    for row in rows:
        key = (row["task"], row["sample_id"])
        for other in row["parent_ids"]:
            if (row["task"], other) in by_id:
                union((*key, "sample"), (row["task"], other, "sample"))
            else:
                code = (
                    "CROSS_TASK_PARENT_LINK"
                    if any(r["sample_id"] == other for r in rows)
                    else "UNRESOLVED_PARENT"
                )
                warnings.append(issue(code, row, parent_id=other))
    groups, hashes, aux = {}, {}, {}
    for row in rows:
        if row["split"] not in EVALUATION_SPLITS:
            continue
        key = find((row["task"], row["sample_id"], "sample"))
        groups.setdefault(key, []).append(row)
        for asset in row["assets"]:
            bucket = hashes if asset["role"] == "input" else aux
            bucket.setdefault((row["task"], asset["sha256"]), []).append(row)

    def conflicts(buckets, code, always_warn=False):
        for members in buckets.values():
            all_splits = {r["split"] for r in members}
            active = {
                r["split"] for r in members if r["use"]["category"] != "quarantined"
            }
            if len(all_splits) > 1:
                record = {
                    "code": code,
                    "task": members[0]["task"],
                    "sample_ids": sorted({r["sample_id"] for r in members}),
                    "splits": sorted(all_splits),
                }
                if always_warn or len(active) <= 1:
                    record["quarantined_conflict"] = not always_warn
                    warnings.append(record)
                else:
                    errors.append(record)

    conflicts(groups, "GROUP_SPLIT_LEAKAGE")
    conflicts(hashes, "INPUT_SHA_SPLIT_LEAKAGE")
    conflicts(aux, "AUXILIARY_SHA_CROSS_SPLIT", always_warn=True)
    # A second global graph reports source leakage across different target tasks.
    # It is a finding, not permission to merge/relabel or an automatic error.
    parent.clear()
    global_ids = {r["sample_id"] for r in rows}
    system_groups, system_hashes = {}, {}
    for row in rows:
        node = (row["sample_id"], "sample")
        for group in {row["group_id"], *row.get("group_ids", [])}:
            union(node, (group, "group"))
        for other in row["parent_ids"]:
            if other in global_ids:
                union(node, (other, "sample"))
    for row in rows:
        if row["split"] in EVALUATION_SPLITS:
            system_groups.setdefault(find((row["sample_id"], "sample")), []).append(row)
            for asset in row["assets"]:
                if asset["role"] == "input":
                    system_hashes.setdefault(asset["sha256"], []).append(row)
    for buckets, code in (
        (system_groups, "SYSTEM_GROUP_CROSS_TASK_SPLIT"),
        (system_hashes, "SYSTEM_INPUT_SHA_CROSS_TASK_SPLIT"),
    ):
        for members in buckets.values():
            if (
                len({r["task"] for r in members}) > 1
                and len({r["split"] for r in members}) > 1
            ):
                warnings.append(
                    {
                        "code": code,
                        "sample_ids": sorted({r["sample_id"] for r in members}),
                        "tasks": sorted({r["task"] for r in members}),
                        "splits": sorted({r["split"] for r in members}),
                        "requires_context_review": True,
                    }
                )
    return {
        "schema_version": SCHEMA,
        "valid": not errors,
        "samples": len(rows),
        "unique_asset_paths": len(identities),
        "counts": [
            {"task": task, "split": split, "samples": n}
            for (task, split), n in sorted(counts.items())
        ],
        "errors": errors,
        "warnings": warnings,
    }


@dataclass(frozen=True)
class Sample:
    metadata: dict
    asset_paths: tuple[Path, ...]

    @property
    def input_paths(self):
        return tuple(
            path
            for asset, path in zip(
                self.metadata["assets"], self.asset_paths, strict=True
            )
            if asset["role"] == "input"
        )


def iter_samples(root, manifest="manifest.jsonl", *, task, split, validate=True):
    """Yield current metadata and paths; no labels/use inference or asset decode.

    Includes quarantined/unlabeled records when selected: caller must inspect
    metadata. validate=False explicitly skips full-package byte/split validation.
    """
    if split not in SPLITS:
        raise ManifestError("SPLIT_INVALID")
    if validate:
        report = validate_manifest(root, manifest)
        if not report["valid"]:
            raise ManifestError(
                "PACKAGE_VALIDATION_FAILED:" + report["errors"][0]["code"]
            )
    for row in read_rows(root, manifest):
        check_schema(row)
        if row["task"] == task and row["split"] == split:
            yield Sample(
                row, tuple(member_path(root, a["path"]) for a in row["assets"])
            )


def iter_usable_samples(
    root, manifest="manifest.jsonl", *, task, split, use_categories, validate=True
):
    """Explicit input-readability selection; never infer ground truth or permission.

    Caller chooses categories and verifies original restrictions. All input
    assets must be present, not marked unavailable, and pass pointer/magic checks.
    Returned annotations may still be unavailable; input_paths selects inputs.
    """
    categories = set(use_categories)
    if (
        not categories
        or not categories <= USE_CATEGORIES
        or "quarantined" in categories
    ):
        raise ManifestError("EXPLICIT_USABLE_CATEGORIES_REQUIRED")
    for sample in iter_samples(
        root, manifest, task=task, split=split, validate=validate
    ):
        row = sample.metadata
        inputs = [
            (asset, path)
            for asset, path in zip(row["assets"], sample.asset_paths, strict=True)
            if asset["role"] == "input"
        ]
        if (
            row["use"]["category"] not in categories
            or row.get("ready") is False
            or not inputs
        ):
            continue
        if all(
            not _not_available(asset)
            and path.is_file()
            and not format_problem(path, asset["media_type"])
            for asset, path in inputs
        ):
            yield sample


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "list"))
    parser.add_argument("--root", required=True)
    parser.add_argument(
        "--manifest", default="manifest.jsonl", help="package-root relative JSONL"
    )
    parser.add_argument("--task")
    parser.add_argument("--split", choices=sorted(SPLITS))
    args = parser.parse_args(argv)
    if args.command == "validate":
        report = validate_manifest(args.root, args.manifest)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["valid"] else 1
    if not args.task or not args.split:
        parser.error("list requires --task and --split")
    try:
        for sample in iter_samples(
            args.root, args.manifest, task=args.task, split=args.split
        ):
            print(json.dumps(sample.metadata, ensure_ascii=False))
    except ManifestError as exc:
        print(json.dumps({"valid": False, "error": str(exc)}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
