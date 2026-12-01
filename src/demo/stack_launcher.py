"""Preflight and supervise the local TrustLens API and web development stack."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Protocol

from src.demo.offline_presets import build_offline_preset_audit
from src.demo.replay import ReplayCatalog

EXPECTED_NODE_VERSION = (24, 18, 0)
EXPECTED_PNPM_VERSION = (11, 20, 0)
MINIMUM_PYTHON_VERSION = (3, 11)
MAXIMUM_PYTHON_VERSION = (3, 13)
API_HOST = "127.0.0.1"
API_PORT = 18080
WEB_HOST = "127.0.0.1"
WEB_PORT = 5173

CommandRunner = Callable[[Sequence[str]], subprocess.CompletedProcess[str]]


class ProcessLike(Protocol):
    def poll(self) -> int | None: ...

    def terminate(self) -> None: ...

    def wait(self, timeout: float | None = None) -> int: ...

    def kill(self) -> None: ...


ProcessFactory = Callable[..., ProcessLike]


def _run_version_command(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )


def _parse_version(value: str) -> tuple[int, int, int] | None:
    normalized = value.strip().lower().removeprefix("v")
    parts = normalized.split(".")
    if len(parts) < 3:
        return None
    try:
        return int(parts[0]), int(parts[1]), int(parts[2].split("-")[0])
    except ValueError:
        return None


def _command_version(
    executable: str,
    arguments: Sequence[str],
    runner: CommandRunner,
) -> tuple[tuple[int, int, int] | None, str | None]:
    resolved = shutil.which(executable)
    if resolved is None:
        return None, f"TOOL_MISSING:{executable}"
    try:
        result = runner([resolved, *arguments])
    except (OSError, subprocess.SubprocessError):
        return None, f"TOOL_VERSION_FAILED:{executable}"
    if result.returncode != 0:
        return None, f"TOOL_VERSION_FAILED:{executable}"
    parsed = _parse_version(result.stdout)
    return (
        (parsed, None)
        if parsed is not None
        else (
            None,
            f"TOOL_VERSION_INVALID:{executable}",
        )
    )


def _port_is_available(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError:
            return False
    return True


def build_stack_preflight(
    project_root: Path,
    *,
    runner: CommandRunner = _run_version_command,
    check_ports: bool = True,
    api_host: str = API_HOST,
    api_port: int = API_PORT,
    web_host: str = WEB_HOST,
    web_port: int = WEB_PORT,
    replay_root: Path | None = None,
) -> dict[str, object]:
    """Return a machine-readable, non-mutating local stack preflight."""

    root = project_root.resolve()
    errors: list[str] = []
    warnings: list[str] = []
    python_version = sys.version_info[:3]
    if not MINIMUM_PYTHON_VERSION <= python_version < MAXIMUM_PYTHON_VERSION:
        errors.append(
            "PYTHON_VERSION_UNSUPPORTED:requires >=3.11,<3.13,"
            f"actual={'.'.join(map(str, python_version))}"
        )
    try:
        import uvicorn  # noqa: F401
    except ImportError:
        errors.append("PYTHON_DEPENDENCY_MISSING:uvicorn")

    node_version, node_error = _command_version("node", ["--version"], runner)
    pnpm_version, pnpm_error = _command_version("pnpm.cmd", ["--version"], runner)
    if node_error:
        errors.append(node_error)
    elif node_version is not None:
        if node_version[0] != EXPECTED_NODE_VERSION[0]:
            errors.append(
                f"NODE_MAJOR_UNSUPPORTED:expected=24,actual={node_version[0]}"
            )
        elif node_version != EXPECTED_NODE_VERSION:
            warnings.append(
                "NODE_PATCH_DRIFT:validated=24.18.0,"
                f"actual={'.'.join(map(str, node_version))}"
            )
    if pnpm_error:
        errors.append(pnpm_error)
    elif pnpm_version != EXPECTED_PNPM_VERSION:
        errors.append(
            "PNPM_VERSION_MISMATCH:expected=11.20.0,"
            f"actual={'.'.join(map(str, pnpm_version or ()))}"
        )

    required_paths = (
        root / "services/api/app.py",
        root / "web/package.json",
        root / "web/pnpm-lock.yaml",
        root / "web/node_modules",
        root / "web/node_modules/vite/bin/vite.js",
        root / "data/cases",
    )
    for path in required_paths:
        if not path.exists():
            errors.append(f"REQUIRED_PATH_MISSING:{path.relative_to(root).as_posix()}")
    preset_report: dict[str, Any] | None = None
    data_root = root / "data/cases"
    if data_root.is_dir():
        preset_report = build_offline_preset_audit(data_root)
        if preset_report["status"] != "passed":
            failed_ids = [str(value) for value in preset_report["failed_case_ids"]]
            errors.append(f"OFFLINE_PRESETS_INVALID:{','.join(failed_ids)}")
    if check_ports:
        for label, host, port in (
            ("api", api_host, api_port),
            ("web", web_host, web_port),
        ):
            if not _port_is_available(host, port):
                errors.append(f"PORT_UNAVAILABLE:{label}:{host}:{port}")
    replay_report: dict[str, object] = {"status": "disabled"}
    if replay_root is not None:
        catalog = ReplayCatalog.from_root(replay_root)
        if catalog.error_code is not None:
            errors.append(f"REPLAY_INVALID:{catalog.error_code}")
            replay_report = {"status": "failed", "error": catalog.error_code}
        elif catalog.replay is not None:
            replay_report = {"status": "passed", **catalog.replay.summary()}
    return {
        "schema_version": "demo_stack_preflight_1.0",
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "warnings": warnings,
        "toolchain": {
            "python": ".".join(map(str, python_version)),
            "node": ".".join(map(str, node_version)) if node_version else None,
            "pnpm": ".".join(map(str, pnpm_version)) if pnpm_version else None,
        },
        "endpoints": {
            "api": f"http://{api_host}:{api_port}",
            "web": f"http://{web_host}:{web_port}",
        },
        "offline_presets": preset_report,
        "replay": replay_report,
    }


def wait_for_endpoint(
    url: str,
    *,
    timeout_seconds: float,
    expected_json: dict[str, object] | None = None,
    watched_process: ProcessLike | None = None,
) -> None:
    """Wait until an HTTP endpoint is healthy or fail with a stable code."""

    deadline = time.monotonic() + timeout_seconds
    last_error = "no response"
    while time.monotonic() < deadline:
        if watched_process is not None and (code := watched_process.poll()) is not None:
            raise RuntimeError(f"STACK_CHILD_EXITED:{url}:code={code}")
        try:
            request = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(request, timeout=2) as response:
                if response.status != 200:
                    last_error = f"HTTP {response.status}"
                elif expected_json is None:
                    return
                else:
                    payload = json.loads(response.read(64 * 1024))
                    if isinstance(payload, dict) and all(
                        payload.get(key) == value
                        for key, value in expected_json.items()
                    ):
                        return
                    last_error = "unexpected JSON response"
        except (
            OSError,
            TimeoutError,
            urllib.error.URLError,
            json.JSONDecodeError,
        ) as exc:
            last_error = type(exc).__name__
        time.sleep(0.2)
    raise RuntimeError(f"STACK_STARTUP_TIMEOUT:{url}:{last_error}")


def stop_processes(processes: Sequence[ProcessLike]) -> None:
    """Terminate only child processes started by the current supervisor."""

    for process in reversed(processes):
        if process.poll() is None:
            process.terminate()
    deadline = time.monotonic() + 5
    for process in reversed(processes):
        remaining = max(0.0, deadline - time.monotonic())
        try:
            process.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def launch_stack(
    project_root: Path,
    *,
    env_file: Path | None = None,
    startup_timeout_seconds: float = 45,
    run_seconds: float | None = None,
    process_factory: ProcessFactory = subprocess.Popen,
    api_host: str = API_HOST,
    api_port: int = API_PORT,
    web_host: str = WEB_HOST,
    web_port: int = WEB_PORT,
    replay_root: Path | None = None,
) -> dict[str, object]:
    """Launch API then web, wait for health, and always clean up child processes."""

    root = project_root.resolve()
    preflight = build_stack_preflight(
        root,
        api_host=api_host,
        api_port=api_port,
        web_host=web_host,
        web_port=web_port,
        replay_root=replay_root,
    )
    if preflight["status"] != "passed":
        raise RuntimeError("DEMO_STACK_PREFLIGHT_FAILED")
    node = shutil.which("node")
    if node is None:  # pragma: no cover - preflight already rejects this
        raise RuntimeError("TOOL_MISSING:node")
    vite_entry = root / "web/node_modules/vite/bin/vite.js"
    api_command = [
        sys.executable,
        "-m",
        "uvicorn",
        "services.api.app:app",
        "--host",
        api_host,
        "--port",
        str(api_port),
    ]
    child_env = os.environ.copy()
    if env_file is not None:
        api_command.extend(["--env-file", str(env_file.resolve())])
    else:
        (root / "artifacts/demo_stack/runtime").mkdir(parents=True, exist_ok=True)
        child_env.update(
            {
                "TRUSTLENS_RUNTIME_PROFILE": "local_fixture",
                "TRUSTLENS_DATA_ROOT": str(root / "data/cases"),
                "TRUSTLENS_ARTIFACT_ROOT": str(root / "artifacts/demo_stack/runtime"),
                "TRUSTLENS_DATABASE_URL": (
                    "sqlite+aiosqlite:///./artifacts/demo_stack/trustlens-demo.db"
                ),
            }
        )
    if replay_root is not None:
        child_env["TRUSTLENS_REPLAY_ROOT"] = str(replay_root.resolve())
    creationflags = (
        subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    )
    processes: list[ProcessLike] = []
    try:
        processes.append(
            process_factory(
                api_command,
                cwd=root,
                env=child_env,
                creationflags=creationflags,
            )
        )
        expected_profile = "local_fallback" if env_file is not None else "local_fixture"
        wait_for_endpoint(
            f"http://{api_host}:{api_port}/health",
            timeout_seconds=startup_timeout_seconds,
            expected_json={
                "status": "ok",
                "profile": expected_profile,
                "database": "ok",
            },
            watched_process=processes[-1],
        )
        processes.append(
            process_factory(
                [
                    node,
                    str(vite_entry),
                    "--host",
                    web_host,
                    "--port",
                    str(web_port),
                    "--strictPort",
                ],
                cwd=root / "web",
                env={
                    **os.environ,
                    "TRUSTLENS_API_TARGET": f"http://{api_host}:{api_port}",
                },
                creationflags=creationflags,
            )
        )
        wait_for_endpoint(
            f"http://{web_host}:{web_port}",
            timeout_seconds=startup_timeout_seconds,
            watched_process=processes[-1],
        )
        result = {
            "schema_version": "demo_stack_launch_1.0",
            "status": "ready",
            "profile": expected_profile,
            "api_url": f"http://{api_host}:{api_port}",
            "web_url": f"http://{web_host}:{web_port}",
            "warnings": preflight["warnings"],
        }
        print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
        if run_seconds is None:
            while all(process.poll() is None for process in processes):
                time.sleep(0.5)
            raise RuntimeError("DEMO_STACK_CHILD_EXITED")
        time.sleep(run_seconds)
        return result
    finally:
        stop_processes(processes)
