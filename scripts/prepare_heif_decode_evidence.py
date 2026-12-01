"""Decode four registered HEIC originals in a separate, private tooling context."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.prepare_metadata_remediation import clean_png, digest
from scripts.prepare_synthetic_material_review import contained, encoded
from src.source_quarantine import is_quarantined_image


def prepare(private_root: Path, decoder_dir: Path, output: Path) -> dict[str, object]:
    if output.exists():
        raise FileExistsError("OUTPUT_EXISTS")
    if output.resolve().is_relative_to(PROJECT_ROOT) or output.resolve().is_relative_to(
        private_root.resolve()
    ):
        raise ValueError("OUTPUT_MUST_BE_PRIVATE_AND_DISJOINT")
    sys.path.insert(0, str(decoder_dir.resolve()))
    decoder = importlib.import_module("pillow_heif")
    decoder.register_heif_opener(thumbnails=False)
    registry_bytes = (
        private_root / "readiness_2026-09-04/source_registry.jsonl"
    ).read_bytes()
    selected = [
        json.loads(line) for line in registry_bytes.splitlines() if line.strip()
    ]
    selected = [
        row for row in selected if row["group_id"] in {"source_001", "source_015"}
    ]
    if len(selected) != 2 or sum(len(row["assets"]) for row in selected) != 4:
        raise ValueError("EXPECTED_TWO_GROUPS_FOUR_ORIGINALS")
    payloads: dict[str, bytes] = {}
    chains = []
    for group in selected:
        for position, asset in enumerate(group["assets"], 1):
            raw = contained(private_root, asset["path"]).read_bytes()
            if (
                digest(raw) != asset["sha256"]
                or len(raw) != asset["bytes"]
                or is_quarantined_image(digest(raw))
            ):
                raise ValueError("RAW_HASH_OR_SIZE_INVALID")
            png, chain = clean_png(raw)
            target = f"{group['group_id']}/image_{position:02d}.png"
            payloads[target] = png
            chains.append(
                {
                    "group_id": group["group_id"],
                    "input_path": asset["path"],
                    "output_path": target,
                    "decoder_version": decoder.__version__,
                    "input_registry_sha256": digest(registry_bytes),
                    **chain,
                }
            )
    payloads["derivation_chains.json"] = encoded(chains)
    payloads["receipt.json"] = encoded(
        {
            "schema_version": "heif_decode_evidence_v1",
            "formal_new_cases": 0,
            "files": {
                name: {"sha256": digest(data), "size_bytes": len(data)}
                for name, data in payloads.items()
            },
        }
    )
    output.mkdir(parents=True)
    for name, data in payloads.items():
        path = contained(output, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        if path.read_bytes() != data:
            raise ValueError("OUTPUT_READBACK_MISMATCH")
    return {
        "group_count": 2,
        "original_count": 4,
        "decoded_count": len(chains),
        "formal_new_cases": 0,
        "output": str(output),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("private-root", "decoder-dir", "output"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.private_root, args.decoder_dir, args.output)))


if __name__ == "__main__":
    main()
