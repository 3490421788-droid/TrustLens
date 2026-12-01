"""Build a small, non-admitted text robustness preview from synthetic smoke Cases."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.schemas import Case

PREVIEW_RULES = ("ascii_punctuation", "sentence_linebreak", "fullwidth_digits")
PREVIEW_CASE_IDS = (
    "case_smoke_001",
    "case_smoke_004",
    "case_smoke_012",
    "case_smoke_011",
)


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def transform_text(text: str, rule: str) -> tuple[str, list[int]]:
    """Return transformed text and each source character's output index."""
    if rule == "ascii_punctuation":
        return text.translate(str.maketrans("，：。", ",:.")), list(range(len(text)))
    if rule == "fullwidth_digits":
        return text.translate(
            str.maketrans("0123456789", "０１２３４５６７８９")
        ), list(range(len(text)))
    if rule == "sentence_linebreak":
        position = text.find("。")
        if position < 0:
            return text, list(range(len(text)))
        return (
            text[: position + 1] + "\n" + text[position + 1 :],
            [index if index <= position else index + 1 for index in range(len(text))],
        )
    raise ValueError(f"unknown preview rule: {rule}")


def mapped_spans(
    source_spans: list[dict[str, object]], positions: list[int]
) -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    for span in source_spans:
        start, end = span["start"], span["end"]
        if not isinstance(start, int) or not isinstance(end, int):
            raise TypeError("source text span indices must be integers")
        if not 0 <= start < end <= len(positions):
            raise ValueError("source text span is outside the post")
        result.append(
            {
                "source_start": start,
                "source_end": end,
                "variant_start": positions[start],
                "variant_end": positions[end - 1] + 1,
                "label": span["label"],
            }
        )
    return result


def load_parent_manifest(path: Path) -> dict[str, dict[str, object]]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return {row["sample_id"]: row for row in rows}


def build_preview(data_root: Path) -> list[dict[str, object]]:
    parents = load_parent_manifest(data_root / "dataset_manifest.jsonl")
    records: list[dict[str, object]] = []
    for case_id in PREVIEW_CASE_IDS:
        parent = parents[case_id]
        case_path = data_root / "cases" / case_id / "case.json"
        case_bytes = case_path.read_bytes()
        case = Case.model_validate_json(case_bytes)
        if case.case_id != case_id or case.source_type != "team_synthetic_pair":
            raise ValueError(
                f"preview source is not the expected synthetic Case: {case_id}"
            )
        source = case.post.content
        source_spans = parent["text_spans"]
        if not isinstance(source_spans, list):
            raise TypeError("parent text_spans must be a list")
        for rule in PREVIEW_RULES:
            variant, positions = transform_text(source, rule)
            if variant == source:
                continue
            records.append(
                {
                    "schema_version": "text_variant_preview_1.0",
                    "variant_id": f"{case_id}_{rule}",
                    "parent_case_id": case_id,
                    "parent_group_id": parent["group_id"],
                    "source_case_path": f"cases/{case_id}/case.json",
                    "source_case_sha256": sha256(case_bytes),
                    "source_text_sha256": sha256(source.encode("utf-8")),
                    "source_split_hint": parent["split"],
                    "source_license_or_permission": parent["license_or_permission"],
                    "generation_method": "deterministic_surface_text_transform_v1",
                    "rule": rule,
                    "parameters": {"rule_version": "1.0"},
                    "variant_text": variant,
                    "variant_text_sha256": sha256(variant.encode("utf-8")),
                    "source_char_to_variant_char": positions,
                    "text_span_mapping": mapped_spans(source_spans, positions),
                    "split": "unassigned_preview",
                    "formal_admission": False,
                    "label_inheritance": "not_approved",
                }
            )
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    if output_dir.exists():
        raise ValueError("preview output directory already exists; refusing overwrite")
    records = build_preview(args.data_root.resolve())
    output_dir.mkdir(parents=True)
    manifest = output_dir / "manifest.jsonl"
    manifest.write_text(
        "".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
            for row in records
        ),
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps(
            {
                "record_count": len(records),
                "manifest_sha256": sha256(manifest.read_bytes()),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
