"""Build deterministic review-collection variants for pipeline preview only."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.schemas import Case, DatasetManifest
from src.schemas.case import Comment


@dataclass(frozen=True)
class ReviewVariantRecipe:
    name: str
    parameters: dict[str, object]


RECIPES = (
    ReviewVariantRecipe("drop_timestamp", {"fields": ["timestamp"]}),
    ReviewVariantRecipe("drop_account", {"fields": ["account_id_hash"]}),
    ReviewVariantRecipe("drop_rating", {"fields": ["rating"]}),
    ReviewVariantRecipe(
        "drop_timestamp_account", {"fields": ["timestamp", "account_id_hash"]}
    ),
    ReviewVariantRecipe("drop_timestamp_rating", {"fields": ["timestamp", "rating"]}),
    ReviewVariantRecipe(
        "drop_account_rating", {"fields": ["account_id_hash", "rating"]}
    ),
    ReviewVariantRecipe(
        "drop_all_behavior_fields",
        {"fields": ["timestamp", "rating", "account_id_hash"]},
    ),
    ReviewVariantRecipe("time_stretch_2", {"factor": 2}),
    ReviewVariantRecipe("time_stretch_6", {"factor": 6}),
    ReviewVariantRecipe("time_stretch_24", {"factor": 24}),
    ReviewVariantRecipe("time_shift_7d", {"days": 7}),
    ReviewVariantRecipe("dilute_neutral_1", {"add_count": 1}),
    ReviewVariantRecipe("dilute_neutral_3", {"add_count": 3}),
    ReviewVariantRecipe("dilute_neutral_8", {"add_count": 8}),
    ReviewVariantRecipe("duplicate_first_1", {"add_count": 1}),
    ReviewVariantRecipe("duplicate_first_3", {"add_count": 3}),
    ReviewVariantRecipe("punctuation_noise", {"suffix": "！！！"}),
)


def _canonical_comments(comments: list[dict[str, object]]) -> bytes:
    return (
        json.dumps(
            comments,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def _numeric(recipe: ReviewVariantRecipe, name: str) -> int:
    value = recipe.parameters.get(name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{recipe.name}.{name} must be an integer")
    return value


def _account_hash(seed: str) -> str:
    return f"sha256:{hashlib.sha256(seed.encode()).hexdigest()}"


def _add_comments(
    comments: list[dict[str, object]], recipe: ReviewVariantRecipe, *, duplicate: bool
) -> list[dict[str, object]]:
    count = _numeric(recipe, "add_count")
    result = deepcopy(comments)
    for index in range(count):
        source = deepcopy(comments[0])
        source["comment_id"] = f"variant_{recipe.name}_{index + 1:02d}"
        source["account_id_hash"] = _account_hash(f"{recipe.name}-account-{index + 1}")
        timestamp = source.get("timestamp")
        if isinstance(timestamp, str):
            source["timestamp"] = (
                datetime.fromisoformat(timestamp) + timedelta(seconds=index + 1)
            ).isoformat()
        if not duplicate:
            source["text"] = f"中性稀释评论 {index + 1:02d}：仍需结合长期使用观察。"
            source["rating"] = float(3 + index % 3)
        result.append(source)
    return result


def _transform(
    comments: list[dict[str, object]], recipe: ReviewVariantRecipe
) -> list[dict[str, object]]:
    result = deepcopy(comments)
    if recipe.name.startswith("drop_"):
        fields = recipe.parameters["fields"]
        if not isinstance(fields, list) or not all(
            isinstance(item, str) for item in fields
        ):
            raise TypeError(f"{recipe.name}.fields must be a string list")
        for comment in result:
            for field in fields:
                comment[field] = None
    elif recipe.name.startswith("time_stretch_"):
        factor = _numeric(recipe, "factor")
        available = [
            datetime.fromisoformat(str(comment["timestamp"]))
            for comment in result
            if comment.get("timestamp") is not None
        ]
        if available:
            anchor = min(available)
            for comment in result:
                if comment.get("timestamp") is not None:
                    timestamp = datetime.fromisoformat(str(comment["timestamp"]))
                    comment["timestamp"] = (
                        anchor + (timestamp - anchor) * factor
                    ).isoformat()
    elif recipe.name == "time_shift_7d":
        days = _numeric(recipe, "days")
        for comment in result:
            if comment.get("timestamp") is not None:
                comment["timestamp"] = (
                    datetime.fromisoformat(str(comment["timestamp"]))
                    + timedelta(days=days)
                ).isoformat()
    elif recipe.name.startswith("dilute_neutral_"):
        result = _add_comments(result, recipe, duplicate=False)
    elif recipe.name.startswith("duplicate_first_"):
        result = _add_comments(result, recipe, duplicate=True)
    elif recipe.name == "punctuation_noise":
        suffix = recipe.parameters["suffix"]
        if not isinstance(suffix, str):
            raise TypeError("punctuation_noise.suffix must be a string")
        for comment in result:
            comment["text"] = f"{comment['text']}{suffix}"
    else:
        raise ValueError(f"unsupported recipe: {recipe.name}")
    return [
        Comment.model_validate(comment).model_dump(mode="json") for comment in result
    ]


def _load_manifest(path: Path) -> list[DatasetManifest]:
    records = [
        DatasetManifest.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not records:
        raise ValueError("dataset manifest is empty")
    return records


def validate_preview(root: Path) -> dict[str, object]:
    root = root.resolve()
    errors: list[str] = []
    try:
        summary = json.loads((root / "summary.json").read_text(encoding="utf-8"))
        lines = (root / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    except (OSError, json.JSONDecodeError) as error:
        return {"status": "failed", "error_count": 1, "errors": [str(error)]}
    if not isinstance(summary, dict):
        return {
            "status": "failed",
            "error_count": 1,
            "errors": ["summary must be an object"],
        }
    records: list[dict[str, Any]] = []
    for line_number, line in enumerate(lines, start=1):
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            errors.append(f"line {line_number}: invalid JSON: {error}")
            continue
        if not isinstance(record, dict):
            errors.append(f"line {line_number}: record must be an object")
            continue
        records.append(record)
    variant_ids = [str(record.get("variant_id", "")) for record in records]
    if len(set(variant_ids)) != len(variant_ids) or any(
        not item for item in variant_ids
    ):
        errors.append("variant_id values must be non-empty and unique")
    operation_counts: Counter[str] = Counter()
    for record in records:
        variant_id = str(record.get("variant_id", "unknown"))
        comments = record.get("comments")
        if not isinstance(comments, list):
            errors.append(f"{variant_id}: comments must be a list")
            continue
        try:
            validated = [
                Comment.model_validate(comment).model_dump(mode="json")
                for comment in comments
            ]
        except Exception as error:  # noqa: BLE001 - report all contract failures
            errors.append(f"{variant_id}: invalid Comment contract: {error}")
            continue
        if len({comment["comment_id"] for comment in validated}) != len(validated):
            errors.append(f"{variant_id}: duplicate comment_id")
        output_sha = hashlib.sha256(_canonical_comments(validated)).hexdigest()
        if output_sha != record.get("output_comments_sha256"):
            errors.append(f"{variant_id}: comments SHA-256 mismatch")
        if len(validated) != record.get("comment_count"):
            errors.append(f"{variant_id}: comment_count mismatch")
        if record.get("formal_admission") is not False:
            errors.append(f"{variant_id}: formal_admission must be false")
        operation_counts[str(record.get("operation", ""))] += 1
    if summary.get("variant_count") != len(records):
        errors.append("summary variant_count mismatch")
    if summary.get("formal_admission_count") != 0:
        errors.append("summary formal_admission_count must be zero")
    if summary.get("operation_counts") != dict(sorted(operation_counts.items())):
        errors.append("summary operation_counts mismatch")
    return {
        "status": "passed" if not errors else "failed",
        "record_count": len(records),
        "error_count": len(errors),
        "errors": errors,
    }


def build_preview(
    data_root: Path,
    dataset_manifest: Path,
    output_root: Path,
    *,
    target_count: int = 200,
) -> dict[str, object]:
    if target_count < 1:
        raise ValueError("target_count must be positive")
    data_root = data_root.resolve()
    dataset_manifest = dataset_manifest.resolve()
    output_root = output_root.resolve()
    if output_root.exists():
        raise FileExistsError(f"output already exists: {output_root}")
    sources: list[tuple[DatasetManifest, Case, list[dict[str, object]]]] = []
    for manifest in sorted(
        _load_manifest(dataset_manifest), key=lambda item: item.sample_id
    ):
        case_path = (data_root / Path(manifest.case_path)).resolve()
        case_path.relative_to(data_root)
        case = Case.model_validate_json(case_path.read_text(encoding="utf-8"))
        if not case.comments:
            continue
        comments = [comment.model_dump(mode="json") for comment in case.comments]
        sources.append((manifest, case, comments))
    capacity = len(sources) * len(RECIPES)
    if target_count > capacity:
        raise ValueError(
            f"target_count {target_count} exceeds recipe capacity {capacity}"
        )

    records: list[dict[str, object]] = []
    for recipe in RECIPES:
        for manifest, case, comments in sources:
            if len(records) >= target_count:
                break
            transformed = _transform(comments, recipe)
            records.append(
                {
                    "schema_version": "review_variant_preview_v1",
                    "variant_id": f"{case.case_id}_{recipe.name}",
                    "parent_case_id": case.case_id,
                    "parent_group_id": manifest.group_id,
                    "parent_split": manifest.split.value,
                    "source_comments_sha256": hashlib.sha256(
                        _canonical_comments(comments)
                    ).hexdigest(),
                    "operation": recipe.name,
                    "parameters": recipe.parameters,
                    "comments": transformed,
                    "comment_count": len(transformed),
                    "output_comments_sha256": hashlib.sha256(
                        _canonical_comments(transformed)
                    ).hexdigest(),
                    "formal_admission": False,
                    "label_inheritance": "not_approved",
                    "admission_reason": (
                        "preview_only_pending_B_DATA_300_and_independent_review"
                    ),
                }
            )
        if len(records) >= target_count:
            break

    operation_counts = Counter(str(record["operation"]) for record in records)
    summary = {
        "schema_version": "review_variant_preview_summary_v1",
        "source_manifest_sha256": hashlib.sha256(
            dataset_manifest.read_bytes()
        ).hexdigest(),
        "source_case_count": len(sources),
        "recipe_count": len(RECIPES),
        "variant_count": len(records),
        "operation_counts": dict(sorted(operation_counts.items())),
        "formal_admission_count": 0,
        "formal_admission": False,
        "limitations": [
            "Parent comments are synthetic smoke data with two comments per Case.",
            "Variants are review-collection perturbations, not independent Cases.",
            "Labels and thresholds require B-DATA-300 plus independent review.",
        ],
    }
    output_root.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(
        tempfile.mkdtemp(prefix=f".{output_root.name}.", dir=output_root.parent)
    )
    try:
        (temporary / "manifest.jsonl").write_text(
            "".join(
                json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
                for record in records
            ),
            encoding="utf-8",
        )
        (temporary / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        validation = validate_preview(temporary)
        if validation["status"] != "passed":
            raise ValueError(f"generated preview validation failed: {validation}")
        temporary.replace(output_root)
    except Exception:
        import shutil

        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--dataset-manifest", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--target-count", type=int, default=200)
    args = parser.parse_args()
    summary = build_preview(
        args.data_root,
        args.dataset_manifest,
        args.output_root,
        target_count=args.target_count,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
