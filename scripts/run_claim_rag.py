"""Run the real local BGE, reranker and Qwen claim verification chain."""

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.claims import (
    CrossEncoderRerankerBackend,
    ModelClaimPipeline,
    QwenEvidenceReviewer,
    SentenceTransformerBGEBackend,
    build_result_fingerprint_payload,
    extract_claims,
    result_fingerprint_sha256,
)


def _load_torch():
    import torch

    return torch


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--text")
    input_group.add_argument("--text-file", type=Path)
    parser.add_argument("--kb-root", type=Path, default=Path("data/kb"))
    parser.add_argument("--model-root", type=Path, required=True)
    parser.add_argument(
        "--output", type=Path, default=Path("artifacts/rag_model_run.json")
    )
    parser.add_argument("--expected-result-fingerprint")
    args = parser.parse_args(argv)
    text = (
        args.text
        if args.text is not None
        else args.text_file.read_text(encoding="utf-8")
    )
    claims = extract_claims(text)
    if not claims:
        raise ValueError("NO_CLAIMS_EXTRACTED")
    started = time.perf_counter()
    pipeline = ModelClaimPipeline(
        args.kb_root,
        SentenceTransformerBGEBackend(args.model_root / "bge-m3"),
        CrossEncoderRerankerBackend(args.model_root / "bge-reranker-v2-m3"),
        QwenEvidenceReviewer(args.model_root / "qwen3.5-4b"),
    )
    device = "unavailable"
    peak_vram_mib = 0.0
    try:
        torch = _load_torch()
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA_UNAVAILABLE")
        torch.cuda.reset_peak_memory_stats()
        device = torch.cuda.get_device_name(0)
        results = pipeline.verify(claims)
        peak_vram_mib = torch.cuda.max_memory_allocated() / 1024 / 1024
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        results = pipeline.fallback_all(claims, error)
    input_sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()
    fingerprint_payload = build_result_fingerprint_payload(input_sha256, results)
    fingerprint_sha256 = result_fingerprint_sha256(fingerprint_payload)
    if args.expected_result_fingerprint is not None and not re.fullmatch(
        r"[0-9a-f]{64}", args.expected_result_fingerprint
    ):
        raise ValueError("RESULT_FINGERPRINT_FORMAT_INVALID")
    fingerprint_matches = (
        args.expected_result_fingerprint is None
        or fingerprint_sha256 == args.expected_result_fingerprint
    )
    record = {
        "schema_version": "rag_model_run_1.0",
        "created_at": datetime.now().astimezone().isoformat(),
        "input_sha256": input_sha256,
        "device": device,
        "elapsed_seconds": time.perf_counter() - started,
        "peak_vram_mib": peak_vram_mib,
        "fallback_count": sum(result.fallback_used for result in results),
        "result_fingerprint": {
            "sha256": fingerprint_sha256,
            "matches_expected": fingerprint_matches,
            "payload": fingerprint_payload,
        },
        "results": [json.loads(result.model_dump_json()) for result in results],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"claims={len(results)} fallback_count={record['fallback_count']} "
        f"elapsed_seconds={record['elapsed_seconds']:.3f} "
        f"peak_vram_mib={record['peak_vram_mib']:.3f} "
        f"result_fingerprint={fingerprint_sha256}"
    )
    if not fingerprint_matches:
        print("failure_code=RESULT_FINGERPRINT_MISMATCH")
        return 3
    return 2 if record["fallback_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
