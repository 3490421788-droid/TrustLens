"""将 FastAPI OpenAPI 合同确定性导出给前端。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# 兼容 README 中直接执行 scripts/*.py 的命令。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from services.api.app import create_app

DEFAULT_OUTPUT = PROJECT_ROOT / "web" / "openapi.json"


def export_openapi(destination: Path = DEFAULT_OUTPUT) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(
        create_app().openapi(),
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    )
    destination.write_text(f"{serialized}\n", encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    export_openapi(args.output)


if __name__ == "__main__":
    main()
