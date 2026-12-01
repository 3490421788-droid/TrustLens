from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

import src.demo.repository_audit as audit_module
from src.demo.repository_audit import (
    REQUIRED_RELEASE_PATHS,
    _find_broken_markdown_links,
    _find_forbidden_tracked_paths,
    build_repository_release_audit,
)


def test_forbidden_paths_detect_private_runtime_and_model_material() -> None:
    findings = _find_forbidden_tracked_paths(
        {
            ".env.example",
            ".env.local",
            "artifacts/README.md",
            "artifacts/run/output.json",
            "models/model.safetensors",
            "private_intake/batch/image.png",
        }
    )

    assert findings == [
        {"path": ".env.local", "reason": "environment_file"},
        {"path": "artifacts/run/output.json", "reason": "runtime_artifact"},
        {
            "path": "models/model.safetensors",
            "reason": "model_secret_or_database_binary",
        },
        {"path": "private_intake/batch/image.png", "reason": "private_intake_material"},
    ]


def test_forbidden_paths_detect_mobile_runtime_model_formats() -> None:
    findings = _find_forbidden_tracked_paths(
        {
            "models/mediapipe/face_landmarker.task",
            "models/ocr/detector.tflite",
        }
    )

    assert findings == [
        {
            "path": "models/mediapipe/face_landmarker.task",
            "reason": "model_secret_or_database_binary",
        },
        {
            "path": "models/ocr/detector.tflite",
            "reason": "model_secret_or_database_binary",
        },
    ]


def test_forbidden_paths_reject_local_env_but_allow_example() -> None:
    assert _find_forbidden_tracked_paths(
        {
            "configs/service.local.env",
            "configs/service.example.env",
            "nested/WORKER.LOCAL.ENV",
        }
    ) == [
        {"path": "configs/service.local.env", "reason": "environment_file"},
        {"path": "nested/WORKER.LOCAL.ENV", "reason": "environment_file"},
    ]


def test_markdown_link_scan_ignores_code_and_external_but_reports_escape(
    tmp_path: Path,
) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "target.md").write_text("target\n", encoding="utf-8")
    (docs / "index.md").write_text(
        "[ok](target.md#part) [web](https://example.com) "
        "`[code](missing.md)` [escape](../../outside.md)\n",
        encoding="utf-8",
    )

    findings = _find_broken_markdown_links(
        tmp_path, {"docs/index.md", "docs/target.md"}
    )

    assert findings == [{"source": "docs/index.md", "target": "../../outside.md"}]


def test_markdown_link_scan_keeps_tracked_directories_and_encoded_paths(
    tmp_path: Path,
) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "target name.txt").write_text("tracked evidence", encoding="utf-8")
    (docs / "local-only").mkdir()
    (docs / "local-only" / "evidence.txt").write_text("ignored", encoding="utf-8")
    (docs / "empty").mkdir()
    (tmp_path / "README.md").write_text(
        "[directory](docs/) [encoded](docs/target%20name.txt#part) "
        "[parent](docs/../docs/target%20name.txt) "
        "[root](./) [local directory](docs/local-only/) "
        "[empty directory](docs/empty/) [missing](docs/missing.txt)\n",
        encoding="utf-8",
    )

    findings = _find_broken_markdown_links(
        tmp_path, {"README.md", "docs/target name.txt", "docs/missing.txt"}
    )

    assert findings == [
        {"source": "README.md", "target": "docs/local-only/"},
        {"source": "README.md", "target": "docs/empty/"},
        {"source": "README.md", "target": "docs/missing.txt"},
    ]


def test_markdown_link_rejects_git_ignored_file_in_clean_worktree(tmp_path: Path) -> None:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        ).stdout

    git("init")
    (tmp_path / "README.md").write_text("[evidence](ignored.txt)\n", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("ignored.txt\n", encoding="utf-8")
    git("add", "README.md", ".gitignore")
    git(
        "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-m", "test fixture",
    )
    (tmp_path / "ignored.txt").write_text("local-only evidence\n", encoding="utf-8")
    assert git("status", "--porcelain", "--untracked-files=all") == ""

    tracked = set(git("ls-files", "-z").split("\0")) - {""}

    assert _find_broken_markdown_links(tmp_path, tracked) == [
        {"source": "README.md", "target": "ignored.txt"}
    ]


@pytest.mark.parametrize("parent_escape", [False, True])
def test_markdown_link_rejects_untracked_alias_and_link_parent_escape(
    tmp_path: Path, parent_escape: bool,
) -> None:
    root = tmp_path / "repository"
    root.mkdir()
    target = (tmp_path / "outside" if parent_escape else root) / "target"
    target.mkdir(parents=True)
    (root / "evidence.txt").write_text("tracked", encoding="utf-8")
    (target / "evidence.txt").write_text("target", encoding="utf-8")
    (target.parent / "evidence.txt").write_text("parent", encoding="utf-8")
    link = root / "alias"
    junction = False
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            pytest.skip("Host cannot create a directory symlink")
        result = subprocess.run(
            ["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True, check=False,
        )
        if result.returncode:
            pytest.skip("Host cannot create a directory symlink or junction")
        junction = True
    try:
        href = "alias/../evidence.txt" if parent_escape else "alias/evidence.txt"
        (root / "README.md").write_text(f"[evidence]({href})\n", encoding="utf-8")
        tracked = {"README.md", "evidence.txt", "target/evidence.txt"}
        assert _find_broken_markdown_links(root, tracked) == [
            {"source": "README.md", "target": href}
        ]
    finally:
        if junction:
            os.rmdir(link)
        else:
            link.unlink()


def test_repository_audit_passes_clean_synced_branch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tracked = set(REQUIRED_RELEASE_PATHS) | {"artifacts/README.md", "src/app.py"}
    for relative_path in tracked:
        path = tmp_path / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("safe\n", encoding="utf-8")

    def fake_git(repo_root: Path, *arguments: str) -> str:
        assert repo_root == tmp_path
        responses = {
            ("rev-parse", "--show-toplevel"): f"{tmp_path}\n",
            ("rev-parse", "HEAD"): "a" * 40 + "\n",
            ("branch", "--show-current"): "integration/INT-M2-UNIFIED\n",
            ("status", "--porcelain", "--untracked-files=all"): "",
            (
                "rev-parse",
                "--abbrev-ref",
                "--symbolic-full-name",
                "@{upstream}",
            ): "origin/integration/INT-M2-UNIFIED\n",
            ("rev-parse", "@{upstream}"): "a" * 40 + "\n",
            ("ls-files", "-z"): "\0".join(sorted(tracked)) + "\0",
            (
                "ls-remote",
                "--heads",
                "origin",
                "integration/INT-M2-UNIFIED",
            ): "a" * 40 + "\trefs/heads/integration/INT-M2-UNIFIED\n",
        }
        return responses[arguments]

    monkeypatch.setattr(audit_module, "_git_text", fake_git)
    report = build_repository_release_audit(
        tmp_path,
        expected_branch="integration/INT-M2-UNIFIED",
        verify_remote=True,
    )

    assert report["status"] == "passed"
    assert report["failed_checks"] == []


def test_repository_audit_fails_closed_on_dirty_wrong_and_unsynced_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tracked = set(REQUIRED_RELEASE_PATHS) | {".env.production"}
    for relative_path in tracked:
        path = tmp_path / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("safe\n", encoding="utf-8")

    def fake_git(repo_root: Path, *arguments: str) -> str:
        responses = {
            ("rev-parse", "--show-toplevel"): f"{tmp_path}\n",
            ("rev-parse", "HEAD"): "b" * 40 + "\n",
            ("branch", "--show-current"): "main\n",
            ("status", "--porcelain", "--untracked-files=all"): " M README.md\n",
            (
                "rev-parse",
                "--abbrev-ref",
                "--symbolic-full-name",
                "@{upstream}",
            ): "origin/main\n",
            ("rev-parse", "@{upstream}"): "a" * 40 + "\n",
            ("ls-files", "-z"): "\0".join(sorted(tracked)) + "\0",
        }
        return responses[arguments]

    monkeypatch.setattr(audit_module, "_git_text", fake_git)
    report = build_repository_release_audit(
        tmp_path, expected_branch="integration/INT-M2-UNIFIED"
    )

    assert report["status"] == "failed"
    assert set(report["failed_checks"]) == {
        "worktree_clean",
        "expected_branch",
        "upstream_snapshot_matches_head",
        "protected_material_untracked",
    }
