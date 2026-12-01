from __future__ import annotations

from pathlib import Path

from src.demo.repository_audit import (
    _find_broken_markdown_links,
    _find_forbidden_tracked_paths,
)


def test_release_audit_rejects_mediapipe_task_model() -> None:
    findings = _find_forbidden_tracked_paths({"models/mediapipe/face_landmarker.task"})

    assert findings == [
        {
            "path": "models/mediapipe/face_landmarker.task",
            "reason": "model_secret_or_database_binary",
        }
    ]


def test_markdown_link_must_target_a_tracked_file(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "index.md").write_text(
        "[local-only evidence](ignored-evidence.md)\n", encoding="utf-8"
    )
    (docs / "ignored-evidence.md").write_text("not in git\n", encoding="utf-8")

    findings = _find_broken_markdown_links(tmp_path, {"docs/index.md"})

    assert findings == [{"source": "docs/index.md", "target": "ignored-evidence.md"}]
