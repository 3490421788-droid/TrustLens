"""Run B-side model-native stability checks without emitting Evidence."""

from __future__ import annotations

import argparse
import contextlib
import gc
import io
import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from model_stability_core import (
    python_runtime,
    run_stability,
    sha256_file,
    write_report,
)


def existing_file(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def existing_directory(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"directory does not exist: {path}")
    return path


def add_common_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--warmup-iterations", type=int, default=2)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")


def input_reference(target_id: str, role: str, path: Path) -> dict[str, Any]:
    return {
        "target_type": "image",
        "target_id": target_id,
        "role": role,
        "path": str(path),
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
    }


def model_file_reference(role: str, path: Path) -> dict[str, Any]:
    return {
        "role": role,
        "path": str(path),
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
    }


def source_commit(source_root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(source_root), "rev-parse", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode != 0:
        raise RuntimeError(f"cannot resolve source commit for {source_root}")
    return result.stdout.strip()


def torch_runtime(torch_module: Any) -> dict[str, Any]:
    runtime = python_runtime()
    runtime.update(
        {
            "torch": torch_module.__version__,
            "cuda_build": torch_module.version.cuda,
            "cuda_available": torch_module.cuda.is_available(),
            "gpu": (
                torch_module.cuda.get_device_name(0)
                if torch_module.cuda.is_available()
                else None
            ),
        }
    )
    return runtime


def cuda_callbacks(
    torch_module: Any,
) -> tuple[Callable[[], None], Callable[[], None], Callable[[], float]]:
    if not torch_module.cuda.is_available():
        raise RuntimeError("CUDA is required for this worker")

    def synchronize() -> None:
        torch_module.cuda.synchronize()

    def reset_peak_memory() -> None:
        torch_module.cuda.reset_peak_memory_stats()

    def peak_memory_mib() -> float:
        return torch_module.cuda.max_memory_allocated() / (1024 * 1024)

    return synchronize, reset_peak_memory, peak_memory_mib


def read_rgb_image(path: Path) -> Any:
    from PIL import Image

    raw_bytes = path.read_bytes()
    with Image.open(io.BytesIO(raw_bytes)) as image:
        return image.convert("RGB")


def run_mediapipe(args: argparse.Namespace) -> dict[str, Any]:
    import mediapipe as mp
    import numpy as np
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import (
        FaceLandmarker,
        FaceLandmarkerOptions,
        RunningMode,
    )

    baseline_image = read_rgb_image(args.baseline_image)
    target_image = read_rgb_image(args.target_image)
    baseline_mp = mp.Image(
        image_format=mp.ImageFormat.SRGB, data=np.asarray(baseline_image)
    )
    target_mp = mp.Image(
        image_format=mp.ImageFormat.SRGB, data=np.asarray(target_image)
    )
    options = FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(args.task_model)),
        running_mode=RunningMode.IMAGE,
        num_faces=1,
        output_face_blendshapes=False,
        output_facial_transformation_matrixes=True,
    )

    def summarize(result: Any) -> dict[str, Any]:
        return {
            "face_count": len(result.face_landmarks),
            "landmark_counts": [len(items) for items in result.face_landmarks],
            "transformation_matrix_count": len(result.facial_transformation_matrixes),
        }

    with FaceLandmarker.create_from_options(options) as landmarker:

        def infer_once() -> Mapping[str, Any]:
            return {
                "baseline": summarize(landmarker.detect(baseline_mp)),
                "target": summarize(landmarker.detect(target_mp)),
            }

        runtime = python_runtime()
        runtime.update(
            {
                "mediapipe": mp.__version__,
                "device": "cpu",
                "model_files": [
                    model_file_reference("face_landmarker_task", args.task_model)
                ],
            }
        )
        return run_stability(
            component="mediapipe_face_landmarker_pair_inputs",
            iterations=args.iterations,
            warmup_iterations=args.warmup_iterations,
            infer_once=infer_once,
            inputs=[
                input_reference("img_before", "before", args.baseline_image),
                input_reference("img_after", "after", args.target_image),
            ],
            transform_chain=[
                {"operation": "decode", "mode": "RGB"},
                {"operation": "face_landmarker", "num_faces": 1},
            ],
            runtime=runtime,
        )


def run_iml_vit(args: argparse.Namespace) -> dict[str, Any]:
    import numpy as np
    import torch

    sys.path.insert(0, str(args.source_root))
    from iml_vit_model import iml_vit_model
    from utils.iml_transforms import get_albu_transforms

    image = np.asarray(read_rgb_image(args.image))
    dummy_mask = np.zeros(image.shape[:2], dtype=np.float32)
    transformed = get_albu_transforms("pad", outputsize=1024)(
        image=image, masks=[dummy_mask]
    )
    input_tensor = transformed["image"].unsqueeze(0).cuda()
    target_tensor = torch.zeros((1, 1, 1024, 1024), device="cuda")

    model = iml_vit_model()
    checkpoint = torch.load(args.checkpoint, map_location="cpu")
    state_dict = (
        checkpoint.get("model", checkpoint)
        if isinstance(checkpoint, dict)
        else checkpoint
    )
    model.load_state_dict(state_dict, strict=True)
    del checkpoint, state_dict
    gc.collect()
    model = model.cuda().eval()
    synchronize, reset_peak_memory, peak_memory_mib = cuda_callbacks(torch)

    with open(os.devnull, "w", encoding="utf-8") as quiet_output:

        def infer_once() -> Mapping[str, Any]:
            with torch.inference_mode(), contextlib.redirect_stdout(quiet_output):
                _, mask, _ = model(input_tensor, target_tensor, target_tensor)
            return {
                "mask_shape": list(mask.shape),
                "mask_min": round(float(mask.min().item()), 8),
                "mask_max": round(float(mask.max().item()), 8),
                "mask_mean": round(float(mask.mean().item()), 8),
                "fraction_above_0_5": round(
                    float((mask >= 0.5).float().mean().item()), 8
                ),
            }

        runtime = torch_runtime(torch)
        runtime.update(
            {
                "source_root": str(args.source_root),
                "source_commit": source_commit(args.source_root),
                "model_files": [model_file_reference("checkpoint", args.checkpoint)],
            }
        )
        return run_stability(
            component="iml_vit_raw_mask",
            iterations=args.iterations,
            warmup_iterations=args.warmup_iterations,
            infer_once=infer_once,
            inputs=[input_reference("img_target", "target", args.image)],
            transform_chain=[
                {"operation": "decode", "mode": "RGB"},
                {
                    "operation": "pad_if_needed",
                    "min_height": 1024,
                    "min_width": 1024,
                    "position": "top_left",
                },
                {"operation": "imagenet_normalize"},
                {"operation": "crop", "box": [0, 0, 1024, 1024]},
            ],
            runtime=runtime,
            synchronize=synchronize,
            reset_peak_memory=reset_peak_memory,
            peak_memory_mib=peak_memory_mib,
        )


def patch_clip_to_local(local_clip_path: Path) -> None:
    from transformers import CLIPModel

    original_loader = CLIPModel.from_pretrained

    def load_local(cls: Any, *unused_args: Any, **kwargs: Any) -> Any:
        kwargs["local_files_only"] = True
        return original_loader(str(local_clip_path), **kwargs)

    CLIPModel.from_pretrained = classmethod(load_local)


def run_co_spy(args: argparse.Namespace) -> dict[str, Any]:
    import torch

    patch_clip_to_local(args.clip_model)
    sys.path.insert(0, str(args.source_root))
    from detectors.progan import CoSpyFusionDetector

    model = CoSpyFusionDetector(
        semantic_weights_path=str(args.semantic_weights),
        artifact_weights_path=str(args.artifact_weights),
    )
    model.load_weights(str(args.fusion_weights))
    model = model.cuda().eval()
    input_tensor = model.test_transform(read_rgb_image(args.image)).unsqueeze(0).cuda()
    synchronize, reset_peak_memory, peak_memory_mib = cuda_callbacks(torch)

    def infer_once() -> Mapping[str, Any]:
        with torch.inference_mode():
            features, logits = model(input_tensor, return_feat=True)
            score = torch.sigmoid(logits)
        return {
            "logit": round(float(logits.flatten()[0].item()), 8),
            "raw_sigmoid_score": round(float(score.flatten()[0].item()), 8),
            "branch_logits": [
                round(float(value), 8) for value in features.flatten().tolist()
            ],
        }

    runtime = torch_runtime(torch)
    runtime.update(
        {
            "source_root": str(args.source_root),
            "source_commit": source_commit(args.source_root),
            "clip_model_root": str(args.clip_model),
            "model_files": [
                model_file_reference("semantic_weights", args.semantic_weights),
                model_file_reference("artifact_weights", args.artifact_weights),
                model_file_reference("fusion_weights", args.fusion_weights),
                model_file_reference(
                    "clip_model_weights", args.clip_model / "model.safetensors"
                ),
            ],
        }
    )
    return run_stability(
        component="co_spy_progan_fusion_raw_score",
        iterations=args.iterations,
        warmup_iterations=args.warmup_iterations,
        infer_once=infer_once,
        inputs=[input_reference("img_target", "target", args.image)],
        transform_chain=[
            {"operation": "decode", "mode": "RGB"},
            {"operation": "resize", "size": 256},
            {"operation": "center_crop", "size": 224},
            {"operation": "branch_specific_normalize"},
        ],
        runtime=runtime,
        synchronize=synchronize,
        reset_peak_memory=reset_peak_memory,
        peak_memory_mib=peak_memory_mib,
    )


def run_aide(args: argparse.Namespace) -> dict[str, Any]:
    import torch

    sys.path.insert(0, str(args.source_root))
    from data.datasets import transform_before_test, transform_train
    from data.dct import DCT_base_Rec_Module
    from models.AIDE import AIDE_Model

    raw_image = transform_before_test(read_rgb_image(args.image))
    dct_parts = DCT_base_Rec_Module()(raw_image)
    input_tensor = torch.stack(
        [transform_train(part) for part in dct_parts] + [transform_train(raw_image)],
        dim=0,
    ).unsqueeze(0)

    model = AIDE_Model(None, None)
    checkpoint = torch.load(args.checkpoint, map_location="cpu")
    state_dict = checkpoint["model"]
    model.load_state_dict(state_dict, strict=True)
    del checkpoint, state_dict
    gc.collect()
    model = model.cuda().eval()
    input_tensor = input_tensor.cuda()
    synchronize, reset_peak_memory, peak_memory_mib = cuda_callbacks(torch)

    def infer_once() -> Mapping[str, Any]:
        with torch.inference_mode():
            logits = model(input_tensor)
            probabilities = torch.softmax(logits.float(), dim=1)
        return {
            "logits": [round(float(value), 8) for value in logits.flatten().tolist()],
            "raw_softmax": [
                round(float(value), 8) for value in probabilities.flatten().tolist()
            ],
        }

    runtime = torch_runtime(torch)
    runtime.update(
        {
            "source_root": str(args.source_root),
            "source_commit": source_commit(args.source_root),
            "model_files": [model_file_reference("checkpoint", args.checkpoint)],
            "known_preprocess_notice": (
                "torchvision 0.15 Resize uses the current antialias=None default"
            ),
        }
    )
    return run_stability(
        component="aide_raw_classification",
        iterations=args.iterations,
        warmup_iterations=args.warmup_iterations,
        infer_once=infer_once,
        inputs=[input_reference("img_target", "target", args.image)],
        transform_chain=[
            {"operation": "decode", "mode": "RGB"},
            {"operation": "dct_reconstruction", "outputs": 4},
            {
                "operation": "resize",
                "size": [256, 256],
                "antialias": "torchvision_0.15_default_none",
            },
            {"operation": "imagenet_normalize"},
            {"operation": "stack", "shape": [1, 5, 3, 256, 256]},
        ],
        runtime=runtime,
        synchronize=synchronize,
        reset_peak_memory=reset_peak_memory,
        peak_memory_mib=peak_memory_mib,
    )


def run_review(args: argparse.Namespace) -> dict[str, Any]:
    import torch

    from src.claims import SentenceTransformerBGEBackend
    from src.claims.model_rag import BGE_M3_REVISION, BGE_M3_SHA256
    from src.review_forensics import HDBSCANClusterBackend, ReviewForensicsAnalyzer
    from src.schemas import Case

    case = Case.model_validate_json(args.case.read_text(encoding="utf-8"))
    if not case.comments:
        raise ValueError("review stability requires at least one comment")
    backend = SentenceTransformerBGEBackend(args.model_dir, device=args.device)
    cluster_backend = HDBSCANClusterBackend()
    analyzer = ReviewForensicsAnalyzer(backend, cluster_backend)

    def infer_once() -> Mapping[str, Any]:
        result = analyzer.analyze(case.comments)
        return {
            "comment_count": result.comment_count,
            "cluster_count": len(result.clusters),
            "suspicious_comment_count": len(result.suspicious_comment_ids),
            "duplicate_comment_count": len(result.duplicate_comment_ids),
            "raw_score": round(result.raw_score, 8),
            "risk_score": round(result.risk_score, 8),
            "input_quality": result.input_quality,
        }

    runtime = torch_runtime(torch)
    runtime.update(
        {
            "device": args.device,
            "bge_revision": BGE_M3_REVISION,
            "bge_snapshot_sha256": BGE_M3_SHA256,
            "cluster_revision": cluster_backend.revision,
        }
    )
    synchronize = None
    reset_peak_memory = None
    peak_memory_mib = None
    if args.device == "cuda":
        synchronize, reset_peak_memory, peak_memory_mib = cuda_callbacks(torch)
    try:
        return run_stability(
            component="bge_m3_hdbscan_review_1000",
            iterations=args.iterations,
            warmup_iterations=args.warmup_iterations,
            infer_once=infer_once,
            inputs=[
                {
                    "target_type": "case_comments",
                    "target_id": case.case_id,
                    "comment_count": len(case.comments),
                    "path": str(args.case),
                    "sha256": sha256_file(args.case),
                    "bytes": args.case.stat().st_size,
                }
            ],
            transform_chain=[
                {"operation": "review_text_normalize", "version": "v3"},
                {
                    "operation": "bge_m3_encode",
                    "normalize_embeddings": True,
                },
                {
                    "operation": "hdbscan",
                    "revision": cluster_backend.revision,
                },
                {"operation": "review_behavior_statistics"},
            ],
            runtime=runtime,
            synchronize=synchronize,
            reset_peak_memory=reset_peak_memory,
            peak_memory_mib=peak_memory_mib,
        )
    finally:
        backend.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run raw B-side model stability checks without emitting Evidence."
    )
    subparsers = parser.add_subparsers(dest="component", required=True)

    mediapipe_parser = subparsers.add_parser("mediapipe")
    add_common_arguments(mediapipe_parser)
    mediapipe_parser.add_argument("--task-model", type=existing_file, required=True)
    mediapipe_parser.add_argument("--baseline-image", type=existing_file, required=True)
    mediapipe_parser.add_argument("--target-image", type=existing_file, required=True)

    iml_parser = subparsers.add_parser("iml-vit")
    add_common_arguments(iml_parser)
    iml_parser.add_argument("--source-root", type=existing_directory, required=True)
    iml_parser.add_argument("--checkpoint", type=existing_file, required=True)
    iml_parser.add_argument("--image", type=existing_file, required=True)

    co_spy_parser = subparsers.add_parser("co-spy")
    add_common_arguments(co_spy_parser)
    co_spy_parser.add_argument("--source-root", type=existing_directory, required=True)
    co_spy_parser.add_argument("--semantic-weights", type=existing_file, required=True)
    co_spy_parser.add_argument("--artifact-weights", type=existing_file, required=True)
    co_spy_parser.add_argument("--fusion-weights", type=existing_file, required=True)
    co_spy_parser.add_argument("--clip-model", type=existing_directory, required=True)
    co_spy_parser.add_argument("--image", type=existing_file, required=True)

    aide_parser = subparsers.add_parser("aide")
    add_common_arguments(aide_parser)
    aide_parser.add_argument("--source-root", type=existing_directory, required=True)
    aide_parser.add_argument("--checkpoint", type=existing_file, required=True)
    aide_parser.add_argument("--image", type=existing_file, required=True)

    review_parser = subparsers.add_parser("review")
    add_common_arguments(review_parser)
    review_parser.add_argument("--case", type=existing_file, required=True)
    review_parser.add_argument("--model-dir", type=existing_directory, required=True)
    review_parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    runners = {
        "mediapipe": run_mediapipe,
        "iml-vit": run_iml_vit,
        "co-spy": run_co_spy,
        "aide": run_aide,
        "review": run_review,
    }
    report = runners[args.component](args)
    write_report(args.output.resolve(), report, args.overwrite)
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if report["acceptance"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
