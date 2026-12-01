"""部署渲染只写配置，双图必须显式提供完整的 Face 路径。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from scripts import configure_candidate_demo as deployment
from services.api.config import ApiSettings


def arguments(tmp_path: Path) -> list[str]:
    return [
        "configure_candidate_demo.py",
        "--deployment-root", str(tmp_path / "assets"),
        "--candidate-runtime-root", str(tmp_path / "frozen-9b"),
        "--session-root", str(tmp_path / "session"),
        "--output-dir", str(tmp_path / "config"),
    ]


@pytest.mark.parametrize("with_face", [False, True])
def test_render_explicit_pair_paths_without_model_access(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, with_face: bool
) -> None:
    argv = arguments(tmp_path)
    face_python = tmp_path / "not-installed-yet" / "bin" / "python"
    face_task = tmp_path / "external-models" / "face_landmarker.task"
    if with_face:
        argv.extend(["--face-python", str(face_python), "--face-task-model", str(face_task)])
    monkeypatch.setattr(sys, "argv", argv)
    deployment.main()

    for name, limit in (("settings.default", 1), ("settings.demo5", 5)):
        payload = json.loads((tmp_path / "config" / f"{name}.json").read_text())
        settings = ApiSettings(_env_file=None, **payload)
        assert settings.xmodal_candidate_analysis_limit == limit
        assert settings.xmodal_enabled
        if with_face:
            assert settings.mediapipe_python == face_python
            assert settings.mediapipe_task_model == face_task
        else:
            assert "mediapipe_python" not in payload
            assert "mediapipe_task_model" not in payload
    candidate = json.loads((tmp_path / "config" / "candidate.json").read_text())
    assert candidate["max_attempts"] == 1
    assert candidate["max_new_tokens"] == 512
    assert not face_python.exists()
    assert not face_task.exists()


@pytest.mark.parametrize("option", ["--face-python", "--face-task-model"])
def test_incomplete_face_configuration_does_not_write_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, option: str
) -> None:
    monkeypatch.setattr(sys, "argv", [*arguments(tmp_path), option, str(tmp_path / "face")])
    with pytest.raises(SystemExit) as error:
        deployment.main()
    assert error.value.code == 2
    assert not (tmp_path / "config").exists()


def test_relative_face_path_does_not_write_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "argv", [
        *arguments(tmp_path), "--face-python", "relative/python",
        "--face-task-model", str(tmp_path / "face.task"),
    ])
    with pytest.raises(ValueError, match="absolute paths"):
        deployment.main()
    assert not (tmp_path / "config").exists()
