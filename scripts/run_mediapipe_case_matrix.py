"""Run MediaPipe Adapter across every complete Case and record structured outcomes."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_run(case_id: str, sequence: int) -> Any:
    from src.schemas import Run

    return Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": f"run_face_smoke_{sequence:03d}",
            "case_id": case_id,
            "status": "analyzing",
            "runtime_profile": "local_fixture",
            "created_at": "2026-08-06T11:00:00+08:00",
            "started_at": "2026-08-06T11:00:01+08:00",
            "finished_at": None,
            "duration_ms": None,
            "modules": [],
            "report_id": None,
            "failure_code": None,
        }
    )


def run_case_matrix(
    *,
    data_root: Path,
    output_root: Path,
    task_model: Path,
    overwrite_artifacts: bool,
) -> dict[str, Any]:
    from src.adapters import (
        AdapterError,
        AdapterRunContext,
        MediaPipeFaceAdapter,
        MediaPipeFaceBackend,
    )
    from src.schemas import Case

    records = load_jsonl(data_root / "dataset_manifest.jsonl")
    outcomes: list[dict[str, Any]] = []
    unexpected_failures = 0
    hash_mismatches = 0
    with MediaPipeFaceBackend(task_model) as backend:
        adapter = MediaPipeFaceAdapter(backend)
        health = adapter.health_check()
        for sequence, record in enumerate(records, start=1):
            case_path = data_root / record["case_path"]
            case = Case.model_validate_json(case_path.read_text(encoding="utf-8"))
            context = AdapterRunContext(
                run=build_run(case.case_id, sequence),
                case_root=case_path.parent,
                output_root=output_root,
                evidence_id=f"EV_FACE_SMOKE_{sequence:03d}",
                created_at=datetime.fromisoformat("2026-08-06T11:00:02+08:00"),
                claim_ids=(f"claim_smoke_{sequence:03d}",),
                allow_artifact_overwrite=overwrite_artifacts,
            )
            try:
                evidence = adapter.analyze(case, context)[0]
            except AdapterError as exc:
                if exc.code == "INPUT_HASH_MISMATCH":
                    hash_mismatches += 1
                outcomes.append(
                    {
                        "sample_id": case.case_id,
                        "status": "adapter_failure",
                        "failure_code": exc.code,
                        "message": exc.message,
                    }
                )
            except Exception as exc:  # noqa: BLE001 - matrix records unexpected types
                unexpected_failures += 1
                outcomes.append(
                    {
                        "sample_id": case.case_id,
                        "status": "unexpected_failure",
                        "exception_type": type(exc).__name__,
                        "message": str(exc),
                    }
                )
            else:
                outcomes.append(
                    {
                        "sample_id": case.case_id,
                        "status": "evidence_emitted",
                        "evidence": evidence.model_dump(mode="json"),
                    }
                )

    evidence_count = sum(
        outcome["status"] == "evidence_emitted" for outcome in outcomes
    )
    failure_counts: dict[str, int] = {}
    for outcome in outcomes:
        failure_code = outcome.get("failure_code")
        if failure_code is not None:
            failure_counts[failure_code] = failure_counts.get(failure_code, 0) + 1
    passed = (
        len(outcomes) == len(records)
        and unexpected_failures == 0
        and hash_mismatches == 0
    )
    return {
        "schema_version": "b_mediapipe_case_matrix_v1",
        "report_type": "internal_adapter_matrix_not_report",
        "status": "passed" if passed else "failed",
        "case_count": len(records),
        "structured_outcome_count": len(outcomes),
        "evidence_count": evidence_count,
        "adapter_failure_count": len(outcomes) - evidence_count,
        "failure_counts": failure_counts,
        "unexpected_failure_count": unexpected_failures,
        "input_hash_mismatch_count": hash_mismatches,
        "backend_health": health,
        "outcomes": outcomes,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=PROJECT_ROOT / "data")
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--task-model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    output = args.output.resolve()
    if output.exists() and not args.overwrite:
        print(
            json.dumps(
                {"status": "failed", "error": f"output already exists: {output}"},
                ensure_ascii=False,
            )
        )
        return 1
    report = run_case_matrix(
        data_root=args.data_root.resolve(),
        output_root=args.output_root.resolve(),
        task_model=args.task_model.resolve(),
        overwrite_artifacts=args.overwrite,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f".{output.name}.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(output)
    print(
        json.dumps(
            {key: value for key, value in report.items() if key != "outcomes"},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
