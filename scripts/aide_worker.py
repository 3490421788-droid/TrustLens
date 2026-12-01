"""Isolated AIDE worker reading one image from stdin."""

import argparse
import contextlib
import gc
import io
import json
import os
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
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    args = build_parser().parse_args()
    image_bytes = sys.stdin.buffer.read()
    if not image_bytes:
        raise ValueError("stdin image bytes are empty")

    import torch
    from PIL import Image

    with Image.open(io.BytesIO(image_bytes)) as source_image:
        source_mode = source_image.mode
        original_width, original_height = source_image.size
        rgb_image = source_image.convert("RGB")

    sys.path.insert(0, str(args.source_root))
    from data.datasets import transform_before_test, transform_train
    from data.dct import DCT_base_Rec_Module
    from models.AIDE import AIDE_Model

    with contextlib.redirect_stdout(sys.stderr):
        raw_image = transform_before_test(rgb_image)
        dct_parts = DCT_base_Rec_Module()(raw_image)
        input_tensor = torch.stack(
            [transform_train(part) for part in dct_parts]
            + [transform_train(raw_image)],
            dim=0,
        ).unsqueeze(0)

        model = AIDE_Model(None, None)
        checkpoint = torch.load(args.checkpoint, map_location="cpu")
        model.load_state_dict(checkpoint["model"], strict=True)
        del checkpoint
        gc.collect()
        model = model.cuda().eval()
        input_tensor = input_tensor.cuda()
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        started_at = time.perf_counter()
        with torch.inference_mode():
            logits = model(input_tensor)
            raw_softmax = torch.softmax(logits.float(), dim=1)
        torch.cuda.synchronize()
        inference_latency_ms = (time.perf_counter() - started_at) * 1000.0
        peak_allocated_memory_mib = torch.cuda.max_memory_allocated() / (1024 * 1024)

    raw_output = {
        "schema_version": "aide_raw_v2",
        "class_order": ["real", "fake"],
        "logits": [float(value) for value in logits.flatten().tolist()],
        "raw_softmax": [float(value) for value in raw_softmax.flatten().tolist()],
    }
    payload = {
        "source_mode": source_mode,
        "original_width": original_width,
        "original_height": original_height,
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
