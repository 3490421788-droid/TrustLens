"""Run one loaded CO-SPY model across a validated image-variant preview."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import platform
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_ROOT = PROJECT_ROOT / "scripts"
if str(SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPT_ROOT))

from build_image_variant_preview import validate_preview
from run_aide_variant_matrix import _sha256_file, _statistics, summarize_observations


def existing_file(value: str) -> Path:
    path = Path(value).resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def existing_directory(value: str) -> Path:
    path = Path(value).resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"directory does not exist: {path}")
    return path


def _source_commit(source_root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(source_root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("cannot resolve CO-SPY source commit")
    return result.stdout.strip()


def _patch_clip_to_local(model_root: Path) -> None:
    from transformers import CLIPModel

    original_loader = CLIPModel.from_pretrained

    def load_local(cls: object, *unused_args: object, **kwargs: object) -> object:
        options = dict(kwargs)
        options["local_files_only"] = True
        return original_loader(str(model_root), **options)

    CLIPModel.from_pretrained = classmethod(load_local)


def _write_report(path: Path, report: dict[str, object]) -> None:
    if path.exists():
        raise FileExistsError(f"output already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def run_matrix(args: argparse.Namespace) -> dict[str, object]:
    import torch

    validation = validate_preview(args.preview_root)
    if validation["status"] != "passed":
        raise ValueError(f"variant preview validation failed: {validation}")
    records = [
        json.loads(line)
        for line in (args.preview_root / "manifest.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]

    _patch_clip_to_local(args.clip_model)
    sys.path.insert(0, str(args.source_root))
    from detectors.progan import CoSpyFusionDetector

    detector = CoSpyFusionDetector(
        semantic_weights_path=str(args.semantic_weights),
        artifact_weights_path=str(args.artifact_weights),
    )
    detector.load_weights(str(args.fusion_weights))
    detector = detector.cuda().eval()

    def infer(path: Path) -> tuple[float, list[float], float]:
        torch.cuda.synchronize()
        started = time.perf_counter_ns()
        with Image.open(path) as opened:
            image = opened.convert("RGB")
        tensor = detector.test_transform(image).unsqueeze(0).cuda()
        with torch.inference_mode():
            features, logits = detector(tensor, return_feat=True)
            raw_score = torch.sigmoid(logits).flatten()[0]
        torch.cuda.synchronize()
        latency_ms = (time.perf_counter_ns() - started) / 1_000_000
        branch_logits = [float(value) for value in features.flatten().tolist()]
        score = float(raw_score.item())
        del tensor, features, logits, raw_score
        return score, branch_logits, latency_ms

    parent_scores: dict[str, float] = {}
    parent_latencies: list[float] = []
    for record in records:
        source_sha = str(record["source_sha256"])
        if source_sha in parent_scores:
            continue
        source_path = (
            args.source_root_images / Path(str(record["source_path"]))
        ).resolve()
        source_path.relative_to(args.source_root_images)
        if _sha256_file(source_path) != source_sha:
            raise ValueError(f"source SHA-256 mismatch: {record['source_path']}")
        score, _, latency_ms = infer(source_path)
        parent_scores[source_sha] = score
        parent_latencies.append(latency_ms)

    torch.cuda.reset_peak_memory_stats()
    observations: list[dict[str, object]] = []
    failure_types: Counter[str] = Counter()
    for record in records:
        try:
            output_path = (
                args.preview_root / Path(str(record["output_path"]))
            ).resolve()
            output_path.relative_to(args.preview_root)
            score, branch_logits, latency_ms = infer(output_path)
            parent_score = parent_scores[str(record["source_sha256"])]
            output_fingerprint = hashlib.sha256(
                json.dumps(branch_logits, separators=(",", ":")).encode()
            ).hexdigest()
            observations.append(
                {
                    "variant_id": record["variant_id"],
                    "parent_pair_id": record["parent_pair_id"],
                    "parent_role": record["parent_role"],
                    "operation": record["operation"],
                    "output_sha256": record["output_sha256"],
                    "status": "completed",
                    "latency_ms": round(latency_ms, 6),
                    "parent_raw_score": round(parent_score, 8),
                    "variant_raw_score": round(score, 8),
                    "absolute_raw_score_drift": round(abs(score - parent_score), 8),
                    "raw_output_fingerprint": output_fingerprint,
                }
            )
        except Exception as error:  # noqa: BLE001 - matrix records failures
            failure_type = type(error).__name__
            failure_types[failure_type] += 1
            observations.append(
                {
                    "variant_id": record.get("variant_id"),
                    "parent_pair_id": record.get("parent_pair_id"),
                    "parent_role": record.get("parent_role"),
                    "operation": record.get("operation"),
                    "output_sha256": record.get("output_sha256"),
                    "status": "failed",
                    "failure_type": failure_type,
                }
            )

    peak_memory = torch.cuda.max_memory_allocated() / (1024 * 1024)
    summary = summarize_observations(observations)
    summary["peak_allocated_memory_mib"] = round(peak_memory, 3)
    summary["parent_image_count"] = len(parent_scores)
    summary["parent_latency_ms"] = _statistics(parent_latencies)
    summary["failure_types"] = dict(sorted(failure_types.items()))
    report = {
        "schema_version": "co_spy_variant_matrix_preview_v1",
        "report_type": "internal_uncalibrated_robustness_preview",
        "runtime": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "cuda_build": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0),
            "source_commit": _source_commit(args.source_root),
            "semantic_weights_sha256": _sha256_file(args.semantic_weights),
            "artifact_weights_sha256": _sha256_file(args.artifact_weights),
            "fusion_weights_sha256": _sha256_file(args.fusion_weights),
            "clip_weights_sha256": _sha256_file(args.clip_model / "model.safetensors"),
        },
        "preview_manifest_sha256": _sha256_file(args.preview_root / "manifest.jsonl"),
        "summary": summary,
        "observations": observations,
        "formal_metric_allowed": False,
        "limitations": [
            "CO-SPY raw sigmoid is not a calibrated fake-image probability.",
            "All parents are fully synthetic and lack independent ground truth.",
            "Absolute score drift is diagnostic only, not accuracy degradation.",
            "This local loaded-model matrix is not full-Agent or server performance.",
        ],
    }
    detector.cpu()
    gc.collect()
    torch.cuda.empty_cache()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview-root", type=existing_directory, required=True)
    parser.add_argument("--source-root-images", type=existing_directory, required=True)
    parser.add_argument("--source-root", type=existing_directory, required=True)
    parser.add_argument("--semantic-weights", type=existing_file, required=True)
    parser.add_argument("--artifact-weights", type=existing_file, required=True)
    parser.add_argument("--fusion-weights", type=existing_file, required=True)
    parser.add_argument("--clip-model", type=existing_directory, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(f"output already exists: {output}")
    report = run_matrix(args)
    _write_report(output, report)
    summary = report["summary"]
    if not isinstance(summary, dict):
        raise TypeError("report summary must be an object")
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
