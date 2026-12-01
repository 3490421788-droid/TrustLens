"""Build a deterministic, self-contained synthetic Case for review stress tests."""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.schemas import Case, Run


def existing_file(value: str) -> Path:
    path = Path(value).resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def _write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def _comments(count: int) -> list[dict[str, object]]:
    if count < 1:
        raise ValueError("count must be positive")
    templates = (
        "包装完整，物流很快。",
        "肤感清爽，后续会继续观察。",
        "第一次使用，暂时没有明显变化。",
        "质地容易推开，气味可以接受。",
        "希望补充成分和检测报告。",
        "活动价格合适，先试用一段时间。",
        "使用后没有不适，效果仍需观察。",
        "页面展示清楚，但功效需要长期验证。",
        "收到的产品密封正常。",
        "个人体验有限，不代表普遍效果。",
    )
    start = datetime(2026, 9, 11, 9, 0, tzinfo=timezone(timedelta(hours=8)))
    rows: list[dict[str, object]] = []
    for index in range(count):
        repeated = index % 5 == 0
        text = templates[(index // 5) % len(templates)]
        if not repeated:
            text = f"独立体验记录 {index + 1:04d}：{templates[index % len(templates)]}"
        account_digest = hashlib.sha256(
            f"stress-account-{index + 1:04d}".encode()
        ).hexdigest()
        rows.append(
            {
                "comment_id": f"stress_comment_{index + 1:04d}",
                "text": text,
                "timestamp": (start + timedelta(seconds=index * 37)).isoformat(),
                "rating": float(3 + index % 3),
                "account_id_hash": f"sha256:{account_digest}",
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-case", type=existing_file, required=True)
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    output_dir = args.output_dir.resolve()
    case_path = output_dir / "case.json"
    run_path = output_dir / "run.json"
    if not args.overwrite and (case_path.exists() or run_path.exists()):
        raise FileExistsError(f"stress case already exists: {output_dir}")

    base = Case.model_validate_json(args.base_case.read_text(encoding="utf-8"))
    case_payload = base.model_dump(mode="json")
    case_payload.update(
        {
            "case_id": f"case_review_stress_{args.count}",
            "source_type": "team_synthetic_stress",
            "comments": _comments(args.count),
            "metadata": {
                **case_payload["metadata"],
                "platform": "synthetic_stress",
                "ingested_at": "2026-09-11T18:00:00+08:00",
            },
        }
    )
    case = Case.model_validate(case_payload)
    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": f"run_review_stress_{args.count}",
            "case_id": case.case_id,
            "status": "analyzing",
            "runtime_profile": "local_fallback",
            "created_at": "2026-09-11T18:00:00+08:00",
            "started_at": "2026-09-11T18:00:01+08:00",
            "finished_at": None,
            "duration_ms": None,
            "modules": [],
            "report_id": None,
            "failure_code": None,
        }
    )

    for image in case.post.images:
        source = args.base_case.parent / Path(image.path)
        if hashlib.sha256(source.read_bytes()).hexdigest() != image.sha256:
            raise ValueError(f"base image hash mismatch: {image.path}")
        destination = output_dir / Path(image.path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

    _write_text_atomic(case_path, case.model_dump_json(indent=2) + "\n")
    _write_text_atomic(run_path, run.model_dump_json(indent=2) + "\n")
    print(case_path)
    print(run_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
