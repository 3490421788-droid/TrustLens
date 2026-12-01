"""Profile SigLIP/Qwen load and inference phases on one saved HTTP snapshot."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path
from time import perf_counter

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.profile_xmodal_cold_start import (
    existing_directory,
    summarize_measurements,
)
from src.adapters.base import sha256_bytes
from src.adapters.xmodal import QwenCrossModalReviewer, SiglipSimilarityBackend
from src.schemas import Case, Evidence


def existing_file(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def _review_fingerprint(review: object) -> str:
    payload = {
        "decision": review.decision.model_dump(mode="json"),  # type: ignore[attr-defined]
        "attempts": review.attempts,  # type: ignore[attr-defined]
        "fallback_used": review.fallback_used,  # type: ignore[attr-defined]
    }
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _resize_for_qwen(
    images: tuple[tuple[object, bytes], ...], max_side: int | None
) -> tuple[tuple[object, bytes], ...]:
    if max_side is None:
        return images
    if max_side < 1:
        raise ValueError("qwen_max_side must be positive")
    resized: list[tuple[object, bytes]] = []
    for case_image, payload in images:
        with Image.open(io.BytesIO(payload)) as source:
            image = source.convert("RGB")
            image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
        resized.append((case_image, buffer.getvalue()))
    return tuple(resized)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=existing_file, required=True)
    parser.add_argument("--case-root", type=existing_directory, required=True)
    parser.add_argument("--snapshot", type=existing_file, required=True)
    parser.add_argument("--siglip-model", type=existing_directory, required=True)
    parser.add_argument("--qwen-model", type=existing_directory, required=True)
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--qwen-max-side", type=int)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.iterations < 1:
        raise ValueError("iterations must be positive")
    case = Case.model_validate_json(args.case.read_text(encoding="utf-8"))
    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    evidence = tuple(
        Evidence.model_validate(item)
        for item in snapshot["evidence"]
        if item["dimension"] != "cross_modal"
    )
    if any(item.case_id != case.case_id for item in evidence):
        raise ValueError("snapshot Evidence belongs to another Case")
    images = []
    for item in case.post.images:
        payload = (args.case_root / item.path).resolve().read_bytes()
        if sha256_bytes(payload) != item.sha256:
            raise ValueError(f"image hash mismatch: {item.image_id}")
        images.append((item, payload))
    frozen_images = tuple(images)
    qwen_images = _resize_for_qwen(frozen_images, args.qwen_max_side)

    phase_values: dict[str, list[float]] = {
        "siglip_load": [],
        "siglip_inference": [],
        "qwen_load": [],
        "qwen_generation": [],
    }
    fingerprints: list[str] = []
    attempts: list[int] = []
    decisions: list[dict[str, object]] = []
    failure_codes: list[str] = []
    for _ in range(args.iterations):
        similarity = SiglipSimilarityBackend(args.siglip_model)
        reviewer = QwenCrossModalReviewer(args.qwen_model)
        try:
            started = perf_counter()
            similarity.prepare()
            phase_values["siglip_load"].append((perf_counter() - started) * 1000.0)
            started = perf_counter()
            similarities = similarity.analyze(case.post.content, frozen_images)
            phase_values["siglip_inference"].append(
                (perf_counter() - started) * 1000.0
            )
        finally:
            similarity.close()
        try:
            started = perf_counter()
            reviewer.prepare()
            phase_values["qwen_load"].append((perf_counter() - started) * 1000.0)
            started = perf_counter()
            try:
                review = reviewer.review(
                    post_content=case.post.content,
                    images=qwen_images,
                    similarities=similarities,
                    upstream_evidence=evidence,
                )
            except (RuntimeError, ValueError) as exc:
                phase_values["qwen_generation"].append(
                    (perf_counter() - started) * 1000.0
                )
                failure_codes.append(str(exc).split(":", maxsplit=1)[0])
                continue
            phase_values["qwen_generation"].append((perf_counter() - started) * 1000.0)
            fingerprints.append(_review_fingerprint(review))
            attempts.append(review.attempts)
            decisions.append(review.decision.model_dump(mode="json"))
        finally:
            reviewer.close()

    report = {
        "schema_version": "xmodal_phase_profile_v1",
        "case_id": case.case_id,
        "source_run_id": snapshot["run"]["run_id"],
        "iterations": args.iterations,
        "qwen_input": {
            "max_side": args.qwen_max_side,
            "source_sha256_unchanged": args.qwen_max_side is None,
        },
        "phases": {
            name: summarize_measurements(values)
            for name, values in phase_values.items()
        },
        "review": {
            "success_count": len(decisions),
            "failure_count": len(failure_codes),
            "failure_codes": failure_codes,
            "output_fingerprint_count": len(set(fingerprints)),
            "output_fingerprints": sorted(set(fingerprints)),
            "attempt_counts": attempts,
            "decisions": decisions,
        },
        "limitations": [
            "单独剖析跨模态模块，不含进程启动、CLI 解析、Evidence 构造与 Artifact 发布。",
            "模型按正式 Adapter 顺序加载和释放；没有测量常驻服务或并发请求。",
        ],
    }
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(f"{output.suffix}.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
