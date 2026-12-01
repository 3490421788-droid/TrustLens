"""python -m scripts.claim60_launch --synthetic [--output NEW_DIRECTORY]."""

import argparse
import json
from pathlib import Path

from .prepare import run_synthetic
from .train import digest, encode, verify_checkpoint


def write_synthetic_output(output, summary, checkpoint):
    path = Path(output)
    path.mkdir(parents=False, exist_ok=False)
    for name, raw in (
        ("runtime.checkpoint.bin", checkpoint),
        ("result.json", encode(summary)),
    ):
        with (path / name).open("xb") as stream:
            stream.write(raw)
        if (path / name).read_bytes() != raw:
            raise ValueError("synthetic artifact readback mismatch")
    verify_checkpoint((path / "runtime.checkpoint.bin").read_bytes(), summary)
    manifest = {
        name: {"bytes": len(raw), "sha256": digest(raw)}
        for name, raw in (
            ("runtime.checkpoint.bin", checkpoint),
            ("result.json", encode(summary)),
        )
    }
    with (path / "manifest.json").open("xb") as stream:
        stream.write(
            encode({"mode": "synthetic", "model_weights": False, "artifacts": manifest})
        )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Claim60 runnable synthetic training preparation"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--synthetic", action="store_true", help="run invented 60-row pipeline"
    )
    mode.add_argument(
        "--plan",
        action="store_true",
        help="print fixed data/model references and next interfaces",
    )
    mode.add_argument(
        "--real", action="store_true", help="explicit next-step restricted local smoke"
    )
    parser.add_argument("--data", help="frozen v3 JSONL; only used by --real")
    parser.add_argument(
        "--model-root", help="existing fixed MacBERT snapshot; only used by --real"
    )
    parser.add_argument(
        "--output", help="new output directory for checkpoint and result"
    )
    parser.add_argument(
        "--device",
        choices=("cpu", "cuda"),
        default=None,
        help="explicit runtime device; only used by --real (default cpu)",
    )
    args = parser.parse_args(argv)
    if args.plan:
        if args.output or args.data or args.model_root or args.device is not None:
            parser.error("--plan is a separate read-only command")
        config = (
            Path(__file__).resolve().parents[2]
            / "configs/experiments/claim60_launch/references.json"
        )
        print(config.read_text(encoding="utf-8"), end="")
        return 0
    if args.real:
        if not all((args.data, args.model_root, args.output)):
            parser.error(
                "--real requires --data, --model-root and a new --output directory"
            )
        from .local import run_local_smoke

        summary = run_local_smoke(
            args.data, args.model_root, args.output, device=args.device
        )
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    if args.data or args.model_root or args.device is not None:
        parser.error(
            "synthetic mode does not accept real input paths or device options"
        )
    summary, checkpoint = run_synthetic()
    if args.output:
        write_synthetic_output(args.output, summary, checkpoint)
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k != "public_inputs"},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
