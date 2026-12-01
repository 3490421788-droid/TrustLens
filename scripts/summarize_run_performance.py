"""Summarize comparable saved TrustLens Run snapshots for stress-test planning."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.evaluation import build_run_performance_report
from src.schemas import Run


def existing_file(value: str) -> Path:
    path = Path(value).resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def _load_run(path: Path) -> Run:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict) and "run" in payload:
        payload = payload["run"]
    return Run.model_validate(payload)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--snapshot", type=existing_file, action="append", required=True
    )
    parser.add_argument("--minimum-runs", type=int, default=20)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = [(path.name, _load_run(path)) for path in args.snapshot]
    report = build_run_performance_report(records, minimum_runs=args.minimum_runs)

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(f"{output.suffix}.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)
    print(output)
    print(
        f"status={report['status']} observations={report['observation_count']} "
        f"configurations={report['configuration_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
