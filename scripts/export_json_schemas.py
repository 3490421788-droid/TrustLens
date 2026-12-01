"""从 Pydantic 模型确定性导出 TrustLens JSON Schema。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import BaseModel

# 兼容 README 中直接执行 scripts/*.py 的命令。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_OUTPUT_DIR = Path(__file__).parents[1] / "src" / "schemas" / "json_schema"


def schema_models() -> tuple[tuple[str, type[BaseModel]], ...]:
    """Import project models after the direct-script path guard has run."""
    from src.schemas import (
        Case,
        DatasetManifest,
        EvaluationGroundTruth,
        Evidence,
        Report,
        Run,
    )

    return (
        ("case.schema.json", Case),
        ("evidence.schema.json", Evidence),
        ("report.schema.json", Report),
        ("run.schema.json", Run),
        ("dataset_manifest.schema.json", DatasetManifest),
        ("evaluation_ground_truth.schema.json", EvaluationGroundTruth),
    )


def export_json_schemas(output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for filename, model in schema_models():
        destination = output_dir / filename
        payload = (
            json.dumps(
                model.model_json_schema(),
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )
        destination.write_text(payload, encoding="utf-8", newline="\n")
        written.append(destination)
    return written


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export TrustLens runtime and evaluation JSON Schemas."
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    for path in export_json_schemas(args.output_dir):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
