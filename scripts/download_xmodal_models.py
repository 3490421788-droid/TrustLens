"""Download and verify the frozen SigLIP 2 cross-modal snapshot."""

import argparse
import json
import sys
from pathlib import Path

from huggingface_hub import snapshot_download

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.claims.model_snapshot import model_download_patterns, verify_model_snapshot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-root", type=Path, required=True)
    parser.add_argument(
        "--lock",
        type=Path,
        default=Path("models/member-a-xmodal-models.lock.json"),
    )
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    lock = json.loads(args.lock.read_text(encoding="utf-8"))
    for model in lock["models"]:
        local_root = args.model_root / model["name"]
        if not args.verify_only:
            snapshot_download(
                repo_id=model["repository"],
                revision=model["revision"],
                local_dir=local_root,
                allow_patterns=model_download_patterns(model),
            )
        verify_model_snapshot(
            local_root,
            model["name"],
            expected_revision=model["revision"],
            lock_path=args.lock,
        )
        print(f"verified={model['name']} revision={model['revision']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
