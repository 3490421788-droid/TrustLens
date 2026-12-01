"""Launch a single candidate API worker, or check JSON without starting a service."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.api.config import ApiSettings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--port", type=int, default=18086)
    args = parser.parse_args()
    settings = ApiSettings(
        _env_file=None, **json.loads(args.settings.read_text(encoding="utf-8"))
    )
    if not settings.xmodal_enabled or settings.xmodal_candidate_manifest is None:
        raise ValueError("this launcher requires an explicit enabled candidate")
    candidate = json.loads(
        settings.xmodal_candidate_manifest.read_text(encoding="utf-8")
    )
    if args.dry_run:
        print(
            json.dumps(
                {
                    "analysis_limit": settings.xmodal_candidate_analysis_limit,
                    "max_attempts": candidate["max_attempts"],
                    "max_new_tokens": candidate["max_new_tokens"],
                    "models_loaded": False,
                    "listening_service_started": False,
                }
            )
        )
        return
    settings.artifact_root.mkdir(parents=True, exist_ok=True)
    settings.data_root.mkdir(parents=True, exist_ok=True)
    os.environ.update(
        {
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK": "True",
            "PADDLE_PDX_CACHE_HOME": str(settings.artifact_root / "paddlex-cache"),
        }
    )
    import uvicorn

    from services.api.app import create_app

    uvicorn.run(create_app(settings), host="127.0.0.1", port=args.port, workers=1)


if __name__ == "__main__":
    main()
