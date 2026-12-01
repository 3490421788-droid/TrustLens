"""Next-step local smoke command. Not executed against real inputs in preparation."""

import json
from pathlib import Path

from .data import prepare_examples
from .prepare import REPO, PublicGit, p3_namespace
from .torch_runtime import TorchRuntime
from .train import TrainingFailure, digest, encode, train_memory, verify_checkpoint

DECODER_PRODUCT = "03ac4e6b462aa4ea2438825387d9b777fe57973c"


def decode_bytes(files, reader=None):
    reader = PublicGit() if reader is None else reader
    with p3_namespace(
        reader, ref=DECODER_PRODUCT, modules=("claim60_model_decoder",)
    ) as module:
        return module("claim60_model_decoder").decode_model(files)


def initialize_device_statistics(device):
    import torch

    if device in ("cuda", "cuda:0"):
        if not torch.cuda.is_available():
            raise ValueError("CUDA requested but unavailable; no CPU fallback")
        torch.cuda.init()
        torch.cuda.reset_peak_memory_stats(0)


def run_local_smoke(data_path, model_root, output, *, device=None):
    import torch

    refs = json.loads(
        (REPO / "configs/experiments/claim60_launch/references.json").read_bytes()
    )
    destination = Path(output)
    destination.mkdir(parents=False, exist_ok=False)
    stage, completed = "data", 0
    try:
        source = Path(data_path).read_bytes()
        examples = prepare_examples(source)
        stage = "model_bytes"
        wanted = {row["path"]: row for row in refs["model"]["members"]}
        files = {}
        for name in refs["model"]["decoder_required_members"]:
            raw = (Path(model_root) / name).read_bytes()
            if (len(raw), digest(raw)) != (
                wanted[name]["bytes"],
                wanted[name]["sha256"],
            ):
                raise ValueError("model snapshot identity mismatch: " + name)
            files[name] = raw
        stage = "model_decode"
        torch.manual_seed(refs["proposed_first_smoke"]["seed"])
        bundle = decode_bytes(files)
        cfg = refs["proposed_first_smoke"]
        selected_device = cfg["device"] if device is None else device
        stage = "runtime_init"
        initialize_device_statistics(selected_device)
        runtime = TorchRuntime(
            bundle,
            learning_rate=cfg["learning_rate"],
            weight_decay=cfg["weight_decay"],
            max_length=cfg["max_length"],
            device=selected_device,
        )
        stage = "training"
        summary, checkpoint = train_memory(
            examples, runtime, epochs=cfg["epochs"], batch_size=cfg["batch_size"]
        )
        completed = summary["optimizer_steps"]
        stage = "checkpoint_write_readback"
        with (destination / "model.checkpoint.bin").open("xb") as stream:
            stream.write(checkpoint)
        saved = verify_checkpoint(
            (destination / "model.checkpoint.bin").read_bytes(), summary
        )
        runtime.restore(saved)
        summary.update(
            {
                "mode": "restricted_local_smoke",
                "model_training_performed": True,
                "real_model_loaded": True,
                "checkpoint_roundtrip": True,
                "source_sha256": digest(source),
                "decoder_product": DECODER_PRODUCT,
            }
        )
        summary["device"] = runtime.device
        summary["dtype"] = "float32"
        if runtime.device == "cuda:0":
            summary["cuda"] = {
                "device_name": torch.cuda.get_device_name(0),
                "peak_allocated_bytes": torch.cuda.max_memory_allocated(0),
                "peak_reserved_bytes": torch.cuda.max_memory_reserved(0),
                "cpu_and_cuda_rng_restored": True,
            }
        with (destination / "result.json").open("xb") as stream:
            stream.write(encode(summary))
        return summary
    except Exception as exc:
        if isinstance(exc, TrainingFailure):
            stage, completed = exc.stage, exc.completed_steps
        with (destination / "failure.json").open("xb") as stream:
            stream.write(
                encode(
                    {
                        "status": "failed",
                        "stage": stage,
                        "completed_steps": completed,
                        "exception_type": type(exc).__name__,
                        "formal_metrics": False,
                    }
                )
            )
        raise
