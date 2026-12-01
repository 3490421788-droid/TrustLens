"""Preflight or supervise the local TrustLens API and web stack."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.run_real_http_smoke import (
    _preflight as real_model_preflight,
)
from scripts.run_real_http_smoke import (
    load_settings,
    validate_env_file_safety,
)
from src.demo.stack_launcher import build_stack_preflight, launch_stack


def existing_file(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def existing_directory(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"directory does not exist: {path}")
    return path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--env-file", type=existing_file)
    parser.add_argument(
        "--replay-root",
        type=existing_directory,
        help="extracted private handoff directory for hash-verified read-only replay",
    )
    parser.add_argument(
        "--case",
        type=existing_file,
        help="required with --env-file to run the existing real-model preflight",
    )
    parser.add_argument("--startup-timeout-seconds", type=float, default=45)
    parser.add_argument("--api-port", type=int, default=18080)
    parser.add_argument("--web-port", type=int, default=5173)
    parser.add_argument(
        "--run-seconds",
        type=float,
        help="automated smoke duration; omit to run until Ctrl+C",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.startup_timeout_seconds <= 0:
        raise ValueError("startup timeout must be positive")
    if args.run_seconds is not None and args.run_seconds < 0:
        raise ValueError("run seconds must not be negative")
    if not 1 <= args.api_port <= 65535 or not 1 <= args.web_port <= 65535:
        raise ValueError("ports must be between 1 and 65535")
    if args.env_file is not None:
        if args.case is None:
            raise ValueError("--case is required with --env-file")
        validate_env_file_safety(args.env_file)
        settings = load_settings(args.env_file)
        from src.schemas import Case

        case = Case.model_validate_json(args.case.read_text(encoding="utf-8"))
        real_model_preflight(args.case, case, settings)
    elif args.case is not None:
        raise ValueError("--case is only valid with --env-file")
    report = build_stack_preflight(
        args.project_root.resolve(),
        api_port=args.api_port,
        web_port=args.web_port,
        replay_root=args.replay_root,
    )
    if args.preflight_only:
        print(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True))
        return 0 if report["status"] == "passed" else 1
    if report["status"] != "passed":
        print(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True))
        return 1
    try:
        launch_stack(
            args.project_root.resolve(),
            env_file=args.env_file,
            startup_timeout_seconds=args.startup_timeout_seconds,
            run_seconds=args.run_seconds,
            api_port=args.api_port,
            web_port=args.web_port,
            replay_root=args.replay_root,
        )
    except KeyboardInterrupt:
        print("DEMO_STACK_STOPPED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
