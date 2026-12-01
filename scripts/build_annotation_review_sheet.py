"""Render a contact sheet for independent review of smoke-case weak masks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TILE_SIZE = (320, 390)
GRID_COLUMNS = 3


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def render_overlay(image_path: Path, mask_path: Path) -> Image.Image:
    with Image.open(image_path) as source:
        image = source.convert("RGB")
    with Image.open(mask_path) as source_mask:
        mask = source_mask.convert("L")
    if image.size != mask.size:
        raise ValueError(f"mask size does not match image: {mask_path}")
    red = Image.new("RGB", image.size, (255, 32, 32))
    alpha = mask.point(lambda value: round(value * 0.38))
    return Image.composite(red, image, alpha)


def build_review_sheet(data_root: Path, output: Path) -> dict[str, object]:
    data_root = data_root.resolve()
    output = output.resolve()
    if output.exists():
        raise FileExistsError(f"refusing to overwrite review sheet: {output}")
    records = load_jsonl(data_root / "annotation_review_queue.jsonl")
    if not records:
        raise ValueError("annotation review queue is empty")

    rows = (len(records) + GRID_COLUMNS - 1) // GRID_COLUMNS
    sheet = Image.new(
        "RGB", (GRID_COLUMNS * TILE_SIZE[0], rows * TILE_SIZE[1]), "white"
    )
    for index, record in enumerate(records):
        meta_path = data_root / record["annotation_meta_path"]
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("review_status") != "pending_member_a_independent_review":
            raise ValueError(f"unexpected annotation review status: {meta_path}")
        case_dir = meta_path.parents[1]
        image_path = case_dir / "images" / "after.png"
        mask_path = meta_path.parent / "changed_region_weak_mask.png"
        overlay = render_overlay(image_path, mask_path)
        overlay.thumbnail((TILE_SIZE[0] - 16, TILE_SIZE[1] - 50))

        tile = Image.new("RGB", TILE_SIZE, (245, 245, 245))
        x = (TILE_SIZE[0] - overlay.width) // 2
        y = 34 + (TILE_SIZE[1] - 42 - overlay.height) // 2
        tile.paste(overlay, (x, y))
        drawing = ImageDraw.Draw(tile)
        drawing.text(
            (8, 8),
            f"{record['sample_id']} / {record['pair_id']} / weak mask",
            fill=(20, 20, 20),
        )
        column = index % GRID_COLUMNS
        row = index // GRID_COLUMNS
        sheet.paste(tile, (column * TILE_SIZE[0], row * TILE_SIZE[1]))

    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, format="JPEG", quality=90, optimize=True)
    return {
        "status": "passed",
        "sample_count": len(records),
        "output": str(output),
        "width": sheet.width,
        "height": sheet.height,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=PROJECT_ROOT / "data")
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "data/cases/annotation_review_contact_sheet.jpg",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        report = build_review_sheet(args.data_root, args.output)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
