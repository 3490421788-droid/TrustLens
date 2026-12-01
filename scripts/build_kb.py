"""Build TrustLens's offline authority KB snapshot."""

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.kb.builder import build_snapshot


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kb-root", type=Path, default=Path("data/kb"))
    parser.add_argument("--chunk-chars", type=int, default=800)
    args = parser.parse_args()
    sources, chunks = build_snapshot(args.kb_root, args.chunk_chars)
    print(f"sources={len(sources)} chunks={len(chunks)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
