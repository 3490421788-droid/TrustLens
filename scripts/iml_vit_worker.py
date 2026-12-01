"""Isolated Python 3.8 worker for one IML-ViT inference from stdin bytes."""

import argparse
import base64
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
    parser.add_argument("--checkpoint", type=existing_file, required=True)
    return parser


def main():
    args = build_parser().parse_args()
    image_bytes = sys.stdin.buffer.read()
    if not image_bytes:
        raise ValueError("stdin image bytes are empty")

    import numpy as np
    import torch
    from PIL import Image

    sys.path.insert(0, str(args.source_root))
    from iml_vit_model import iml_vit_model
    from utils.iml_transforms import get_albu_transforms

    with Image.open(io.BytesIO(image_bytes)) as source_image:
        source_mode = source_image.mode
        original_width, original_height = source_image.size
        image = np.asarray(source_image.convert("RGB"))

    dummy_mask = np.zeros(image.shape[:2], dtype=np.float32)
    transformed = get_albu_transforms("pad", outputsize=1024)(
        image=image, masks=[dummy_mask]
    )
    input_tensor = transformed["image"].unsqueeze(0).cuda()
    target_tensor = torch.zeros((1, 1, 1024, 1024), device="cuda")

    with contextlib.redirect_stdout(sys.stderr):
        model = iml_vit_model()
        checkpoint = torch.load(args.checkpoint, map_location="cpu")
        state_dict = checkpoint.get("model", checkpoint)
        model.load_state_dict(state_dict, strict=True)
        model = model.cuda().eval()
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        started_at = time.perf_counter()
        with torch.inference_mode():
            _, mask, _ = model(input_tensor, target_tensor, target_tensor)
        torch.cuda.synchronize()
        inference_latency_ms = (time.perf_counter() - started_at) * 1000.0
        peak_allocated_memory_mib = torch.cuda.max_memory_allocated() / (1024 * 1024)

    mask_array = mask[0, 0].detach().float().cpu().numpy()
    threshold = 0.5
    mask_uint8 = np.rint(np.clip(mask_array, 0.0, 1.0) * 255.0).astype(np.uint8)
    mask_buffer = io.BytesIO()
    Image.fromarray(mask_uint8, mode="L").save(
        mask_buffer, format="PNG", optimize=False, compress_level=9
    )
    raw_output = {
        "schema_version": "iml_vit_raw_v1",
        "mask_shape": [int(value) for value in mask.shape],
        "mask_min": float(mask_array.min()),
        "mask_max": float(mask_array.max()),
        "mask_mean": float(mask_array.mean()),
        "fraction_above_threshold": float((mask_array >= threshold).mean()),
        "threshold": threshold,
    }
    payload = {
        "source_mode": source_mode,
        "original_width": original_width,
        "original_height": original_height,
        "output_width": 1024,
        "output_height": 1024,
        "mask_png_base64": base64.b64encode(mask_buffer.getvalue()).decode("ascii"),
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
