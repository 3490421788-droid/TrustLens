"""Fail-closed repository checks before publishing or handing off a release branch."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import unquote, urlsplit

PROTECTED_SUFFIXES = {
    ".bin",
    ".ckpt",
    ".db",
    ".gguf",
    ".key",
    ".onnx",
    ".pb",
    ".p12",
    ".pem",
    ".pfx",
    ".pt",
    ".pth",
    ".safetensors",
    ".sqlite",
    ".sqlite3",
    ".task",
    ".tflite",
}
REQUIRED_RELEASE_PATHS = {
    ".env.example",
    "DATA_CARD.md",
    "MODEL_MANIFEST.md",
    "README.md",
    "competition_requirements/赛事要求与验收清单.md",
    "docs/demo/int-m2-live-demo-runbook-2026-09-11.md",
    "docs/数据与运行合同.md",
    "docs/项目执行看板.md",
}
MARKDOWN_LINK_PATTERN = re.compile(
    r"!?\[[^\]]*\]\((?P<target><[^>]+>|[^\s)]+)(?:\s+['\"][^'\"]*['\"])?\)"
)
FENCED_CODE_PATTERN = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_PATTERN = re.compile(r"`[^`]*`")


def _git_text(repo_root: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or "unknown error"
        raise RuntimeError(f"git {' '.join(arguments)} failed: {message}")
    return result.stdout


def _find_forbidden_tracked_paths(paths: set[str]) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    for value in sorted(paths):
        normalized = value.replace("\\", "/")
        lowered = normalized.lower()
        path = PurePosixPath(normalized)
        reason: str | None = None
        if lowered.startswith("artifacts/") and lowered != "artifacts/readme.md":
            reason = "runtime_artifact"
        elif (
            path.name.lower().startswith(".env") and path.name != ".env.example"
        ) or path.name.lower().endswith(".local.env"):
            reason = "environment_file"
        elif path.suffix.lower() in PROTECTED_SUFFIXES:
            reason = "model_secret_or_database_binary"
        elif lowered.startswith("private_intake/") or "/private_intake/" in lowered:
            reason = "private_intake_material"
        if reason is not None:
            findings.append({"path": normalized, "reason": reason})
    return findings


def _find_broken_markdown_links(
    repo_root: Path, tracked_paths: set[str]
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    tracked_directories = {
        parent.as_posix()
        for path in tracked_paths
        for parent in PurePosixPath(path).parents
    }
    for source in sorted(
        path for path in tracked_paths if path.lower().endswith(".md")
    ):
        source_path = repo_root / source
        try:
            markdown = source_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            findings.append({"source": source, "target": "<unreadable_utf8>"})
            continue
        visible_markdown = INLINE_CODE_PATTERN.sub(
            "", FENCED_CODE_PATTERN.sub("", markdown)
        )
        for match in MARKDOWN_LINK_PATTERN.finditer(visible_markdown):
            target = match.group("target").strip("<>")
            parsed = urlsplit(target)
            if not target or target.startswith("#") or parsed.scheme or parsed.netloc:
                continue
            relative_target = unquote(parsed.path).replace("\\", "/")
            if not relative_target:
                continue
            # Keep the lexical path as well: an untracked symlink to a tracked
            # target also disappears from a clean checkout.
            normalized = Path(os.path.abspath(source_path.parent / relative_target))
            resolved = (source_path.parent / relative_target).resolve()
            try:
                target_paths = (
                    normalized.relative_to(repo_root).as_posix(),
                    resolved.relative_to(repo_root).as_posix(),
                )
                parents_are_tracked = True
                for parent in (source_path.parent / relative_target).parents:
                    if parent == repo_root or not parent.is_relative_to(repo_root):
                        break
                    parent_path = Path(os.path.abspath(parent)).relative_to(repo_root)
                    if (
                        parent_path.as_posix() not in tracked_directories
                        and parent_path.as_posix() not in tracked_paths
                    ):
                        parents_are_tracked = False
                        break
            except ValueError:
                findings.append({"source": source, "target": target})
                continue
            if not resolved.exists() or not parents_are_tracked or any(
                path not in tracked_paths
                and not (resolved.is_dir() and path in tracked_directories)
                for path in target_paths
            ):
                findings.append({"source": source, "target": target})
    return findings


def _check(name: str, is_passed: bool, detail: Any) -> dict[str, Any]:
    return {
        "name": name,
        "status": "passed" if is_passed else "failed",
        "detail": detail,
    }


def build_repository_release_audit(
    repo_root: Path,
    *,
    expected_branch: str | None = None,
    verify_remote: bool = False,
    max_tracked_bytes: int = 10 * 1024 * 1024,
) -> dict[str, Any]:
    """Return a machine-readable publication audit without mutating the repository."""

    root = repo_root.resolve()
    if max_tracked_bytes <= 0:
        raise ValueError("max_tracked_bytes must be positive")
    actual_root = Path(
        _git_text(root, "rev-parse", "--show-toplevel").strip()
    ).resolve()
    if actual_root != root:
        raise ValueError(f"repo_root must be the Git top level: {actual_root}")

    head = _git_text(root, "rev-parse", "HEAD").strip()
    branch = _git_text(root, "branch", "--show-current").strip()
    worktree_lines = [
        line
        for line in _git_text(
            root, "status", "--porcelain", "--untracked-files=all"
        ).splitlines()
        if line
    ]
    checks: list[dict[str, Any]] = [
        _check(
            "worktree_clean", not worktree_lines, {"entry_count": len(worktree_lines)}
        ),
        _check(
            "expected_branch",
            expected_branch is None or branch == expected_branch,
            {"actual": branch, "expected": expected_branch},
        ),
    ]

    upstream = ""
    upstream_head = ""
    try:
        upstream = _git_text(
            root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"
        ).strip()
        upstream_head = _git_text(root, "rev-parse", "@{upstream}").strip()
        upstream_matches = upstream_head == head
        upstream_detail: dict[str, Any] = {
            "head": head,
            "upstream": upstream,
            "upstream_head": upstream_head,
        }
    except RuntimeError:
        upstream_matches = False
        upstream_detail = {"head": head, "upstream": None, "upstream_head": None}
    checks.append(
        _check("upstream_snapshot_matches_head", upstream_matches, upstream_detail)
    )

    if verify_remote:
        remote_matches = False
        remote_detail: dict[str, Any] = {"head": head, "remote": None, "branch": None}
        if "/" in upstream:
            remote, remote_branch = upstream.split("/", 1)
            rows = _git_text(
                root, "ls-remote", "--heads", remote, remote_branch
            ).splitlines()
            remote_head = rows[0].split()[0] if len(rows) == 1 else None
            remote_matches = remote_head == head
            remote_detail = {
                "head": head,
                "remote": remote,
                "branch": remote_branch,
                "remote_head": remote_head,
            }
        checks.append(_check("remote_head_matches_head", remote_matches, remote_detail))

    tracked_paths = {
        item for item in _git_text(root, "ls-files", "-z").split("\0") if item
    }
    forbidden = _find_forbidden_tracked_paths(tracked_paths)
    checks.append(_check("protected_material_untracked", not forbidden, forbidden))

    oversized: list[dict[str, Any]] = []
    for relative_path in sorted(tracked_paths):
        file_path = root / relative_path
        if file_path.is_file():
            size = file_path.stat().st_size
            if size > max_tracked_bytes:
                oversized.append({"path": relative_path, "bytes": size})
    checks.append(
        _check(
            "tracked_file_size_limit",
            not oversized,
            {"limit_bytes": max_tracked_bytes, "files": oversized},
        )
    )

    missing_required = sorted(REQUIRED_RELEASE_PATHS - tracked_paths)
    checks.append(
        _check("required_release_docs", not missing_required, missing_required)
    )
    broken_links = _find_broken_markdown_links(root, tracked_paths)
    checks.append(_check("markdown_internal_links", not broken_links, broken_links))
    failed_checks = [item["name"] for item in checks if item["status"] == "failed"]
    return {
        "schema_version": "repository_release_audit_1.0",
        "status": "passed" if not failed_checks else "failed",
        "repository": str(root),
        "branch": branch,
        "head": head,
        "checks": checks,
        "failed_checks": failed_checks,
    }
