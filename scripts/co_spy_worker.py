"""Isolated CO-SPY ProGAN fusion worker reading one image from stdin."""

import argparse
import contextlib
import io
import json
import platform
import sys
import time
from pathlib import Path


def existing_file(value):
    path = Path(value).resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def existing_directory(value):
    path = Path(value).resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"directory does not exist: {path}")
    return path


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=existing_directory, required=True)
    parser.add_argument("--semantic-weights", type=existing_file, required=True)
    parser.add_argument("--artifact-weights", type=existing_file, required=True)
    parser.add_argument("--fusion-weights", type=existing_file, required=True)
    parser.add_argument("--clip-model-root", type=existing_directory, required=True)
    return parser


def patch_clip_to_local(local_clip_path):
    from transformers import CLIPModel

    original_loader = CLIPModel.from_pretrained

    def load_local(cls, *unused_args, **kwargs):
        kwargs["local_files_only"] = True
        return original_loader(str(local_clip_path), **kwargs)

    CLIPModel.from_pretrained = classmethod(load_local)


def main():
    args = build_parser().parse_args()
    image_bytes = sys.stdin.buffer.read()
    if not image_bytes:
        raise ValueError("stdin image bytes are empty")

    import torch
    from PIL import Image

    patch_clip_to_local(args.clip_model_root)
    sys.path.insert(0, str(args.source_root))
    from detectors.progan import CoSpyFusionDetector

    with Image.open(io.BytesIO(image_bytes)) as source_image:
        source_mode = source_image.mode
        original_width, original_height = source_image.size
        rgb_image = source_image.convert("RGB")

    with contextlib.redirect_stdout(sys.stderr):
        model = CoSpyFusionDetector(
            semantic_weights_path=str(args.semantic_weights),
            artifact_weights_path=str(args.artifact_weights),
        )
        model.load_weights(str(args.fusion_weights))
        resize_transform, crop_transform, tensor_transform = (
            model.test_transform.transforms
        )
        resized_image = resize_transform(rgb_image)
        resized_width, resized_height = resized_image.size
        cropped_image = crop_transform(resized_image)
        input_tensor = tensor_transform(cropped_image).unsqueeze(0).cuda()
        model = model.cuda().eval()

        crop_width, crop_height = cropped_image.size
        crop_left = round((resized_width - crop_width) / 2.0)
        crop_top = round((resized_height - crop_height) / 2.0)
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        started_at = time.perf_counter()
        with torch.inference_mode():
            features, logits = model(input_tensor, return_feat=True)
            raw_sigmoid_score = torch.sigmoid(logits)
        torch.cuda.synchronize()
        inference_latency_ms = (time.perf_counter() - started_at) * 1000.0
        peak_allocated_memory_mib = torch.cuda.max_memory_allocated() / (1024 * 1024)

    raw_output = {
        "schema_version": "co_spy_progan_raw_v1",
        "logit": float(logits.flatten()[0].item()),
        "raw_sigmoid_score": float(raw_sigmoid_score.flatten()[0].item()),
        "branch_logits": [float(value) for value in features.flatten().tolist()],
    }
    payload = {
        "source_mode": source_mode,
        "original_width": original_width,
        "original_height": original_height,
        "resized_width": resized_width,
        "resized_height": resized_height,
        "crop_left": crop_left,
        "crop_top": crop_top,
        "crop_right": crop_left + crop_width,
        "crop_bottom": crop_top + crop_height,
        "raw_output": raw_output,
        "runtime": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "cuda_build": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0),
            "inference_latency_ms": round(inference_latency_ms, 4),
            "peak_allocated_memory_mib": round(peak_allocated_memory_mib, 3),
        },
    }
    sys.stdout.write(
        json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
