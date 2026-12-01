from __future__ import annotations

import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest

from src.demo.stack_launcher import (
    build_stack_preflight,
    launch_stack,
    stop_processes,
    wait_for_endpoint,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _runner(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    executable = Path(command[0]).name.lower()
    version = "v24.15.0\n" if executable.startswith("node") else "11.20.0\n"
    return subprocess.CompletedProcess(command, 0, stdout=version, stderr="")


def _project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    for relative in (
        "services/api/app.py",
        "web/package.json",
        "web/pnpm-lock.yaml",
        "web/node_modules/vite/bin/vite.js",
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("placeholder", encoding="utf-8")
    (root / "web/node_modules").mkdir(exist_ok=True)
    cases_root = root / "data/cases"
    cases_root.mkdir(parents=True)
    for case_id in ("case_smoke_001", "case_smoke_004", "case_smoke_012", "case_smoke_011"):
        shutil.copytree(PROJECT_ROOT / "data/cases" / case_id, cases_root / case_id)
    return root


def test_preflight_reports_patch_drift_as_warning(tmp_path: Path, monkeypatch) -> None:
    root = _project(tmp_path)
    monkeypatch.setattr("src.demo.stack_launcher.shutil.which", lambda value: value)

    report = build_stack_preflight(root, runner=_runner, check_ports=False)

    assert report["status"] == "passed"
    assert report["errors"] == []
    assert report["warnings"] == ["NODE_PATCH_DRIFT:validated=24.18.0,actual=24.15.0"]


def test_preflight_fails_for_missing_runtime_paths(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr("src.demo.stack_launcher.shutil.which", lambda value: value)

    report = build_stack_preflight(tmp_path, runner=_runner, check_ports=False)

    assert report["status"] == "failed"
    assert isinstance(report["errors"], list)
    assert "REQUIRED_PATH_MISSING:web/node_modules" in report["errors"]


class _Process:
    def __init__(
        self, *, requires_kill: bool = False, initial_code: int | None = None
    ) -> None:
        self.requires_kill = requires_kill
        self.initial_code = initial_code
        self.terminated = False
        self.killed = False

    def poll(self) -> int | None:
        return -9 if self.killed else self.initial_code

    def terminate(self) -> None:
        self.terminated = True

    def wait(self, timeout: float | None = None) -> int:
        if self.requires_kill and not self.killed:
            raise subprocess.TimeoutExpired("child", timeout or 0)
        return -9 if self.killed else 0

    def kill(self) -> None:
        self.killed = True


def test_stop_processes_escalates_only_when_needed() -> None:
    cooperative = _Process()
    stuck = _Process(requires_kill=True)

    stop_processes([cooperative, stuck])

    assert cooperative.terminated is True
    assert cooperative.killed is False
    assert stuck.terminated is True
    assert stuck.killed is True


def test_launch_failure_cleans_up_every_started_child(
    tmp_path: Path, monkeypatch
) -> None:
    root = _project(tmp_path)
    children: list[_Process] = []
    health_calls = 0

    def factory(*args: object, **kwargs: object) -> _Process:
        child = _Process()
        children.append(child)
        return child

    def wait(*args: object, **kwargs: object) -> None:
        nonlocal health_calls
        health_calls += 1
        if health_calls == 2:
            raise RuntimeError("web failed")

    monkeypatch.setattr(
        "src.demo.stack_launcher.build_stack_preflight",
        lambda *args, **kwargs: {"status": "passed", "warnings": []},
    )
    monkeypatch.setattr("src.demo.stack_launcher.shutil.which", lambda value: value)
    monkeypatch.setattr("src.demo.stack_launcher.wait_for_endpoint", wait)

    with pytest.raises(RuntimeError, match="web failed"):
        launch_stack(root, process_factory=factory)

    assert len(children) == 2
    assert all(child.terminated for child in children)


def test_endpoint_wait_fails_immediately_when_child_exits() -> None:
    child = _Process(initial_code=7)

    with pytest.raises(RuntimeError, match="STACK_CHILD_EXITED:.*code=7"):
        wait_for_endpoint(
            "http://127.0.0.1:1/health",
            timeout_seconds=30,
            watched_process=child,
        )
