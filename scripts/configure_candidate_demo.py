"""Render path-only deployment templates; never inspect or load model assets."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from string import Template

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.api.config import ApiSettings


def absolute_root(value: str) -> str:
    if not (PurePosixPath(value).is_absolute() or PureWindowsPath(value).is_absolute()):
        raise ValueError("deployment roots must be explicit absolute paths")
    if "$" in value or "<" in value or ">" in value:
        raise ValueError("replace root placeholders before rendering")
    return value.replace("\\", "/").rstrip("/") or "/"


def expand(value, variables):
    if isinstance(value, str):
        return Template(value).substitute(variables)
    if isinstance(value, dict):
        return {key: expand(item, variables) for key, item in value.items()}
    if isinstance(value, list):
        return [expand(item, variables) for item in value]
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deployment-root", required=True)
    parser.add_argument("--candidate-runtime-root", required=True)
    parser.add_argument("--session-root", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--face-python", help="Explicit isolated Face interpreter.")
    parser.add_argument("--face-task-model", help="Explicit locked Face task file.")
    args = parser.parse_args()
    if bool(args.face_python) != bool(args.face_task_model):
        parser.error("--face-python and --face-task-model must be supplied together")
    face_settings = (
        {
            "mediapipe_python": absolute_root(args.face_python),
            "mediapipe_task_model": absolute_root(args.face_task_model),
        }
        if args.face_python
        else {}
    )
    output = args.output_dir.resolve()
    variables = {
        "DEPLOY_ROOT": absolute_root(args.deployment_root),
        "CANDIDATE_RUNTIME_ROOT": absolute_root(args.candidate_runtime_root),
        "SESSION_ROOT": absolute_root(args.session_root),
        "CONFIG_ROOT": output.as_posix(),
    }
    rendered = {}
    for name in ("candidate", "settings.default", "settings.demo5"):
        template = ROOT / "configs/deployment" / f"{name}.template.json"
        rendered[name] = expand(
            json.loads(template.read_text(encoding="utf-8")), variables
        )
    for name, expected in (("settings.default", 1), ("settings.demo5", 5)):
        rendered[name].update(face_settings)
        settings = ApiSettings(_env_file=None, **rendered[name])
        if settings.xmodal_candidate_analysis_limit != expected:
            raise ValueError("deployment template analysis budget changed")
    targets = [output / f"{name}.json" for name in rendered]
    if any(path.exists() or path.is_symlink() for path in targets):
        raise FileExistsError("refusing to replace existing deployment configuration")
    output.mkdir(parents=True, exist_ok=True)
    for name, data in rendered.items():
        with (output / f"{name}.json").open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    print(
        json.dumps(
            {"status": "CONFIGURATION_RENDERED", "files": [str(p) for p in targets]}
        )
    )


if __name__ == "__main__":
    main()
