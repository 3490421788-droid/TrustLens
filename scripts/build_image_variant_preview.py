"""Build deterministic robustness variants without admitting new main Cases."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw


@dataclass(frozen=True)
class VariantRecipe:
    name: str
    output_suffix: str
    parameters: dict[str, object]


RECIPES = (
    VariantRecipe("jpeg_q95", ".jpg", {"quality": 95, "subsampling": 2}),
    VariantRecipe("jpeg_q80", ".jpg", {"quality": 80, "subsampling": 2}),
    VariantRecipe("jpeg_q60", ".jpg", {"quality": 60, "subsampling": 2}),
    VariantRecipe("resize_roundtrip_75", ".png", {"scale": 0.75}),
    VariantRecipe("resize_roundtrip_50", ".png", {"scale": 0.50}),
    VariantRecipe("center_crop_95", ".png", {"fraction": 0.95}),
    VariantRecipe("center_crop_85", ".png", {"fraction": 0.85}),
    VariantRecipe("gamma_085", ".png", {"gamma": 0.85}),
    VariantRecipe(
        "watermark_overlay",
        ".png",
        {"label": "SYNTHETIC PREVIEW", "opacity": 96},
    ),
    VariantRecipe(
        "screenshot_simulation",
        ".jpg",
        {"content_scale": 0.90, "quality": 85, "background_rgb": [242, 242, 242]},
    ),
    VariantRecipe(
        "webp_q80",
        ".webp",
        {"quality": 80, "method": 6},
    ),
    VariantRecipe(
        "platform_double_jpeg",
        ".jpg",
        {"first_quality": 90, "second_quality": 82, "subsampling": 2},
    ),
    VariantRecipe(
        "chat_screenshot_png",
        ".png",
        {"content_scale": 0.82, "top_bar_fraction": 0.09, "bottom_bar_fraction": 0.11},
    ),
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resize_roundtrip(image: Image.Image, scale: float) -> Image.Image:
    width, height = image.size
    reduced = image.resize(
        (max(1, round(width * scale)), max(1, round(height * scale))),
        Image.Resampling.LANCZOS,
    )
    return reduced.resize((width, height), Image.Resampling.LANCZOS)


def _center_crop(image: Image.Image, fraction: float) -> Image.Image:
    width, height = image.size
    crop_width = max(1, round(width * fraction))
    crop_height = max(1, round(height * fraction))
    left = (width - crop_width) // 2
    top = (height - crop_height) // 2
    cropped = image.crop((left, top, left + crop_width, top + crop_height))
    return cropped.resize((width, height), Image.Resampling.LANCZOS)


def _gamma(image: Image.Image, gamma: float) -> Image.Image:
    lookup = [round(255 * ((value / 255) ** gamma)) for value in range(256)]
    return image.point(lookup * 3)


def _screenshot_simulation(image: Image.Image, scale: float) -> Image.Image:
    width, height = image.size
    content = image.resize(
        (max(1, round(width * scale)), max(1, round(height * scale))),
        Image.Resampling.LANCZOS,
    )
    canvas = Image.new("RGB", (width, height), (242, 242, 242))
    canvas.paste(
        content, ((width - content.width) // 2, (height - content.height) // 2)
    )
    return canvas


def _chat_screenshot_simulation(
    image: Image.Image,
    content_scale: float,
    top_bar_fraction: float,
    bottom_bar_fraction: float,
) -> Image.Image:
    width, height = image.size
    top_bar = max(1, round(height * top_bar_fraction))
    bottom_bar = max(1, round(height * bottom_bar_fraction))
    available_height = max(1, height - top_bar - bottom_bar)
    scale = min(
        (width * content_scale) / width,
        (available_height * content_scale) / height,
    )
    content = image.resize(
        (
            max(1, round(width * scale)),
            max(1, round(height * scale)),
        ),
        Image.Resampling.LANCZOS,
    )
    canvas = Image.new("RGB", (width, height), (236, 240, 243))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, width, top_bar - 1), fill=(224, 230, 234))
    draw.rectangle(
        (0, height - bottom_bar, width, height - 1), fill=(248, 249, 250)
    )
    dot_radius = max(1, min(width, height) // 128)
    dot_y = max(dot_radius, top_bar // 2)
    for index, color in enumerate(((115, 128, 137), (152, 164, 171), (115, 128, 137))):
        dot_x = width - (index + 2) * dot_radius * 3
        draw.ellipse(
            (dot_x - dot_radius, dot_y - dot_radius, dot_x + dot_radius, dot_y + dot_radius),
            fill=color,
        )
    canvas.paste(
        content,
        (
            (width - content.width) // 2,
            top_bar + (available_height - content.height) // 2,
        ),
    )
    return canvas


def _double_jpeg(
    image: Image.Image, first_quality: int, second_quality: int, subsampling: int
) -> bytes:
    first = io.BytesIO()
    image.save(
        first,
        format="JPEG",
        quality=first_quality,
        subsampling=subsampling,
        optimize=False,
        progressive=False,
    )
    with Image.open(io.BytesIO(first.getvalue())) as reopened:
        reopened.load()
        decoded = reopened.convert("RGB")
    second = io.BytesIO()
    decoded.save(
        second,
        format="JPEG",
        quality=second_quality,
        subsampling=subsampling,
        optimize=False,
        progressive=False,
    )
    return second.getvalue()


def _watermark_overlay(image: Image.Image, opacity: int) -> Image.Image:
    base = image.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    step_x = max(180, image.width // 4)
    step_y = max(120, image.height // 5)
    for y in range(step_y // 2, image.height, step_y):
        for x in range(step_x // 4, image.width, step_x):
            draw.text((x, y), "SYNTHETIC PREVIEW", fill=(255, 255, 255, opacity))
    return Image.alpha_composite(base, overlay).convert("RGB")


def _numeric_parameter(recipe: VariantRecipe, name: str) -> float:
    value = recipe.parameters.get(name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{recipe.name}.{name} must be numeric")
    return float(value)


def _variant_bytes(image: Image.Image, recipe: VariantRecipe) -> bytes:
    rgb = image.convert("RGB")
    output = io.BytesIO()
    if recipe.name.startswith("jpeg_"):
        rgb.save(
            output,
            format="JPEG",
            quality=int(_numeric_parameter(recipe, "quality")),
            subsampling=int(_numeric_parameter(recipe, "subsampling")),
            optimize=False,
            progressive=False,
        )
    elif recipe.name.startswith("resize_roundtrip_"):
        _resize_roundtrip(rgb, _numeric_parameter(recipe, "scale")).save(
            output, format="PNG", optimize=False
        )
    elif recipe.name.startswith("center_crop_"):
        _center_crop(rgb, _numeric_parameter(recipe, "fraction")).save(
            output, format="PNG", optimize=False
        )
    elif recipe.name.startswith("gamma_"):
        _gamma(rgb, _numeric_parameter(recipe, "gamma")).save(
            output, format="PNG", optimize=False
        )
    elif recipe.name == "watermark_overlay":
        _watermark_overlay(rgb, int(_numeric_parameter(recipe, "opacity"))).save(
            output, format="PNG", optimize=False
        )
    elif recipe.name == "screenshot_simulation":
        _screenshot_simulation(rgb, _numeric_parameter(recipe, "content_scale")).save(
            output,
            format="JPEG",
            quality=int(_numeric_parameter(recipe, "quality")),
            subsampling=2,
            optimize=False,
            progressive=False,
        )
    elif recipe.name == "webp_q80":
        rgb.save(
            output,
            format="WEBP",
            quality=int(_numeric_parameter(recipe, "quality")),
            method=int(_numeric_parameter(recipe, "method")),
            lossless=False,
        )
    elif recipe.name == "platform_double_jpeg":
        return _double_jpeg(
            rgb,
            int(_numeric_parameter(recipe, "first_quality")),
            int(_numeric_parameter(recipe, "second_quality")),
            int(_numeric_parameter(recipe, "subsampling")),
        )
    elif recipe.name == "chat_screenshot_png":
        _chat_screenshot_simulation(
            rgb,
            _numeric_parameter(recipe, "content_scale"),
            _numeric_parameter(recipe, "top_bar_fraction"),
            _numeric_parameter(recipe, "bottom_bar_fraction"),
        ).save(output, format="PNG", optimize=False)
    else:
        raise ValueError(f"unsupported recipe: {recipe.name}")
    return output.getvalue()


def _load_source_rows(source_root: Path) -> list[dict[str, Any]]:
    manifest = source_root / "manifest.jsonl"
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(
        manifest.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        payload = json.loads(line)
        if not isinstance(payload, dict):
            raise TypeError(f"manifest line {line_number} must be an object")
        rows.append(payload)
    if not rows:
        raise ValueError("source manifest is empty")
    pair_ids = [str(row.get("pair_id", "")) for row in rows]
    if any(not pair_id for pair_id in pair_ids):
        raise ValueError("every source row requires pair_id")
    if len(set(pair_ids)) != len(pair_ids):
        raise ValueError("source pair_id values must be unique")
    return rows


def validate_preview(output_root: Path) -> dict[str, object]:
    output_root = output_root.resolve()
    errors: list[str] = []
    try:
        summary_payload = json.loads(
            (output_root / "summary.json").read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as error:
        return {"status": "failed", "errors": [f"invalid summary: {error}"]}
    if not isinstance(summary_payload, dict):
        return {"status": "failed", "errors": ["summary must be an object"]}
    records: list[dict[str, Any]] = []
    try:
        lines = (
            (output_root / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
        )
        for line_number, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            payload = json.loads(line)
            if not isinstance(payload, dict):
                errors.append(f"manifest line {line_number} is not an object")
                continue
            records.append(payload)
    except (OSError, json.JSONDecodeError) as error:
        errors.append(f"invalid manifest: {error}")

    variant_ids = [str(record.get("variant_id", "")) for record in records]
    output_paths = [str(record.get("output_path", "")) for record in records]
    if len(set(variant_ids)) != len(variant_ids) or any(
        not item for item in variant_ids
    ):
        errors.append("variant_id values must be non-empty and unique")
    if len(set(output_paths)) != len(output_paths) or any(
        not item for item in output_paths
    ):
        errors.append("output_path values must be non-empty and unique")

    operation_counts: Counter[str] = Counter()
    for record in records:
        variant_id = str(record.get("variant_id", "unknown"))
        relative = Path(str(record.get("output_path", "")))
        if relative.is_absolute() or ".." in relative.parts:
            errors.append(f"{variant_id}: unsafe output_path")
            continue
        candidate = (output_root / relative).resolve()
        try:
            candidate.relative_to(output_root)
        except ValueError:
            errors.append(f"{variant_id}: output_path escapes root")
            continue
        if not candidate.is_file():
            errors.append(f"{variant_id}: output file missing")
            continue
        payload = candidate.read_bytes()
        if hashlib.sha256(payload).hexdigest() != record.get("output_sha256"):
            errors.append(f"{variant_id}: output SHA-256 mismatch")
        if len(payload) != record.get("output_bytes"):
            errors.append(f"{variant_id}: output byte count mismatch")
        try:
            with Image.open(io.BytesIO(payload)) as image:
                decoded_format = image.format
                image.load()
                if image.size != (record.get("width"), record.get("height")):
                    errors.append(f"{variant_id}: decoded dimensions mismatch")
                declared_format = record.get("container_format")
                if record.get("schema_version") == "image_variant_preview_v2" and not isinstance(
                    declared_format, str
                ):
                    errors.append(f"{variant_id}: container_format is required")
                elif isinstance(declared_format, str) and decoded_format != declared_format:
                    errors.append(f"{variant_id}: decoded container format mismatch")
        except (OSError, ValueError) as error:
            errors.append(f"{variant_id}: image decode failed: {error}")
        if record.get("formal_admission") is not False:
            errors.append(f"{variant_id}: preview must not be formally admitted")
        operation_counts[str(record.get("operation", ""))] += 1

    if summary_payload.get("variant_count") != len(records):
        errors.append("summary variant_count mismatch")
    if summary_payload.get("formal_admission_count") != 0:
        errors.append("summary formal_admission_count must be zero")
    if summary_payload.get("operation_counts") != dict(
        sorted(operation_counts.items())
    ):
        errors.append("summary operation_counts mismatch")
    return {
        "status": "passed" if not errors else "failed",
        "record_count": len(records),
        "decoded_image_count": len(records)
        - sum("decode failed" in error for error in errors),
        "error_count": len(errors),
        "errors": errors,
    }


def build_preview(source_root: Path, output_root: Path) -> dict[str, object]:
    source_root = source_root.resolve()
    output_root = output_root.resolve()
    if output_root.exists():
        raise FileExistsError(f"output already exists: {output_root}")
    manifest_path = source_root / "manifest.jsonl"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"source manifest does not exist: {manifest_path}")
    rows = _load_source_rows(source_root)
    output_root.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(
        tempfile.mkdtemp(prefix=f".{output_root.name}.", dir=output_root.parent)
    )
    records: list[dict[str, object]] = []
    source_hashes: set[str] = set()
    try:
        for row in rows:
            pair_id = str(row["pair_id"])
            for role, field in (
                ("baseline", "baseline_image"),
                ("manipulated", "manipulated_image"),
            ):
                relative_source = Path(str(row[field]))
                source_path = (source_root / relative_source).resolve()
                source_path.relative_to(source_root)
                source_sha256 = _sha256_file(source_path)
                source_hashes.add(source_sha256)
                with Image.open(source_path) as opened:
                    opened.load()
                    image = opened.convert("RGB")
                for recipe in RECIPES:
                    variant_id = f"{pair_id}_{role}_{recipe.name}"
                    relative_output = (
                        Path("images")
                        / pair_id
                        / (f"{role}_{recipe.name}{recipe.output_suffix}")
                    )
                    output_path = temporary / relative_output
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    payload = _variant_bytes(image, recipe)
                    output_path.write_bytes(payload)
                    with Image.open(io.BytesIO(payload)) as verified:
                        container_format = verified.format
                        verified.verify()
                    records.append(
                        {
                            "schema_version": "image_variant_preview_v2",
                            "variant_id": variant_id,
                            "parent_pair_id": pair_id,
                            "parent_role": role,
                            "parent_group_id": f"source_{pair_id}",
                            "split": "unassigned_preview",
                            "source_path": relative_source.as_posix(),
                            "source_sha256": source_sha256,
                            "operation": recipe.name,
                            "parameters": recipe.parameters,
                            "output_path": relative_output.as_posix(),
                            "output_sha256": hashlib.sha256(payload).hexdigest(),
                            "output_bytes": len(payload),
                            "container_format": container_format,
                            "width": image.width,
                            "height": image.height,
                            "formal_admission": False,
                            "admission_reason": (
                                "preview_only_pending_B_DATA_300_and_independent_review"
                            ),
                            "label_inheritance": "not_approved",
                            "pixel_mask_available": False,
                        }
                    )

        records.sort(key=lambda item: str(item["variant_id"]))
        manifest_output = temporary / "manifest.jsonl"
        manifest_output.write_text(
            "".join(
                json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
                for record in records
            ),
            encoding="utf-8",
        )
        summary = {
            "schema_version": "image_variant_preview_summary_v2",
            "source_manifest_sha256": _sha256_file(manifest_path),
            "source_pair_count": len(rows),
            "source_image_count": len(rows) * 2,
            "unique_source_sha256_count": len(source_hashes),
            "recipe_count": len(RECIPES),
            "variant_count": len(records),
            "operation_counts": dict(
                sorted(Counter(str(record["operation"]) for record in records).items())
            ),
            "formal_admission_count": 0,
            "formal_admission": False,
            "limitations": [
                "All source images are fully synthetic.",
                "Variants are not independent main Cases.",
                "No pixel masks are available for this source set.",
                "Split and label inheritance require B-DATA-300 plus independent review.",
            ],
        }
        (temporary / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        validation = validate_preview(temporary)
        if validation["status"] != "passed":
            raise ValueError(f"generated preview validation failed: {validation}")
        temporary.replace(output_root)
        return summary
    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    summary = build_preview(args.source_root, args.output_root)
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
