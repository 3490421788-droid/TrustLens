"""Complete invented 60-row fixtures. No private v3 file or generator imported."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from scripts import claim_type_60_label_use_core_v1 as c


def fixture_rows():
    rows = []
    for i in range(60):
        text = f"SYNTHETIC_STAGE_R_{i:03}_中文甲乙" + ("🙂" if i == 1 else "")
        labels = [c.LABELS[i % 5]] if i % 6 != 5 else []
        if i == 1:
            labels = ["endorsement", "medical"]
        rows.append(
            {
                "sample_id": f"synthetic_r_{i:03}",
                "group_id": f"fixture_group_{i // 6}",
                "text": text,
                "text_sha256": c.sha(text.encode()),
                "target": {"start": 0, "end": len(text)},
                "proposed_labels": labels,
                "approved_labels": None,
                "review_status": "draft",
                "created_by_role": "synthetic_fixture_author",
                "reviewed_by_role": None,
                "approved_at": None,
                "dataset_version": "claim_type_development_pipeline_smoke_2026-09-15_v3",
                "dataset_role": "development_pipeline_smoke",
                "development_partition": "development",
                "split_proposal": None,
                "split_frozen": False,
                "template_family_id": "synthetic_fixture_recipe",
                "source": {
                    "source_type": "team_created_ai_assisted_synthetic_text",
                    "generation_tool": "synthetic_fixture",
                    "exact_model_id": None,
                    "exact_model_id_status": "synthetic_only",
                    "recipe_version": "synthetic_recipe",
                    "external_text_copied": False,
                    "human_responsibility": "synthetic_test_only",
                },
                "license_or_permission": {
                    "status": "synthetic_fixture",
                    "basis": "synthetic_only",
                    "allowed_uses": [
                        "internal_supervised_training_pipeline_smoke_after_independent_approval"
                    ],
                    "public_redistribution": False,
                    "synthetic_disclosure_required": True,
                },
                "training_authorized": False,
                "factual_truth_label": None,
            }
        )
    return rows


def serialized(rows):
    return b"".join(c.canonical(r) for r in rows)


def derived(rows):
    raw = serialized(rows)
    return c._derive_mapping(raw, size=len(raw), digest=c.sha(raw))


def schema_bytes():
    return (
        Path(__file__).absolute().parents[1]
        / "configs/data/claim_type_60_label_use_record_v1.schema.json"
    ).read_bytes()


def fixture_record(rows=None):
    mapping = derived(rows or fixture_rows())
    schema = c.strict_json(schema_bytes())

    def fill(node):
        if "const" in node:
            return copy.deepcopy(node["const"])
        if node["type"] == "object":
            return {k: fill(v) for k, v in node["properties"].items()}
        raise AssertionError("dynamic fields filled separately")

    result = {}
    for k, v in schema["properties"].items():
        if k not in ("mapping", "mapping_sha256"):
            result[k] = fill(v)
    result.update(mapping)
    return result


def test_complete_fields_match_inherited_contract():
    assert set(fixture_rows()[0]) == c.ROW_FIELDS
    assert set(fixture_rows()[0]["source"]) == c.SOURCE_FIELDS
    assert set(fixture_rows()[0]["license_or_permission"]) == c.PERMISSION_FIELDS


def test_complete_sixty_algorithm_and_order():
    rows = fixture_rows()
    result = derived(rows)
    assert len(result["mapping"]) == 60
    e = result["mapping"][1]
    assert e["ordinal"] == 2
    assert e["proposed_labels"] == ["endorsement", "medical"]
    assert e["label_vector"] == [0, 0, 0, 1, 1]
    assert e["target"]["end"] == len(rows[1]["text"])
    assert e["target"]["end"] != len(rows[1]["text"].encode())
    assert result["mapping"][5]["label_vector"] == [0] * 5
    assert all("text" not in e for e in result["mapping"])
    assert result == derived(rows)
    assert e["source_row_raw_sha256"] == c.sha(c.canonical(rows[1]))
    assert e["source_row_raw_sha256"] != c.sha(c.canonical(rows[1])[:-1])
    assert c.ROW_DOMAIN.endswith(b"\x00") and c.MAP_DOMAIN.endswith(b"\x00")


@pytest.mark.parametrize("count", [0, 3, 59, 61])
def test_count(count):
    rows = fixture_rows()
    if count == 61:
        rows.append(copy.deepcopy(rows[-1]))
    else:
        rows = rows[:count]
    raw = serialized(rows) or b"\n"
    with pytest.raises(c.Claim60Error, match="ROW_COUNT"):
        c._derive_mapping(raw, size=len(raw), digest=c.sha(raw))


@pytest.mark.parametrize(
    "field,value,code",
    [
        ("approved_labels", [], "TYPE"),
        ("review_status", "approved", "VALUE"),
        ("training_authorized", True, "VALUE"),
        ("training_authorized", 0, "TYPE"),
        ("split_frozen", True, "VALUE"),
        ("split_frozen", 0, "TYPE"),
        ("split_proposal", "train", "TYPE"),
        ("factual_truth_label", "real", "TYPE"),
        ("dataset_role", "test", "VALUE"),
        ("development_partition", "train", "VALUE"),
        ("dataset_version", "v2", "VALUE"),
        ("text_sha256", "a" * 64, "TEXT_SHA"),
        ("proposed_labels", [True], "LABELS"),
        ("proposed_labels", ["time_promise"], "LABELS"),
        ("proposed_labels", ["medical", "medical"], "LABELS"),
        ("proposed_labels", None, "LABELS"),
        ("sample_id", "", "STRING"),
        ("sample_id", 1, "STRING"),
        ("created_by_role", False, "STRING"),
    ],
)
def test_row_mutations(field, value, code):
    rows = fixture_rows()
    rows[0][field] = value
    with pytest.raises(c.Claim60Error, match=code):
        derived(rows)


@pytest.mark.parametrize(
    "group,field,value,code",
    [
        ("target", "start", False, "TYPE"),
        ("target", "end", 1.0, "TYPE"),
        ("target", "end", 1, "VALUE"),
        ("source", "external_text_copied", 0, "TYPE"),
        ("source", "external_text_copied", True, "VALUE"),
        ("source", "source_type", "unknown", "VALUE"),
        ("source", "generation_tool", 1, "STRING"),
        ("source", "exact_model_id", [], "STRING"),
        ("license_or_permission", "public_redistribution", 0, "TYPE"),
        ("license_or_permission", "public_redistribution", True, "VALUE"),
        ("license_or_permission", "synthetic_disclosure_required", False, "VALUE"),
        ("license_or_permission", "allowed_uses", [], "PERMISSION_USES"),
        ("license_or_permission", "allowed_uses", [True], "PERMISSION_USES"),
        ("license_or_permission", "basis", None, "STRING"),
    ],
)
def test_nested_mutations(group, field, value, code):
    rows = fixture_rows()
    rows[0][group][field] = value
    with pytest.raises(c.Claim60Error, match=code):
        derived(rows)


@pytest.mark.parametrize("section", [None, "target", "source", "license_or_permission"])
@pytest.mark.parametrize("operation", ["add", "delete"])
def test_source_fields(section, operation):
    rows = fixture_rows()
    obj = rows[0] if section is None else rows[0][section]
    if operation == "add":
        obj["execution_authorized"] = True
    else:
        obj.pop(next(iter(obj)))
    with pytest.raises(c.Claim60Error, match="FIELDS"):
        derived(rows)


@pytest.mark.parametrize("kind", ["id", "text"])
def test_duplicates(kind):
    rows = fixture_rows()
    if kind == "id":
        rows[1]["sample_id"] = rows[0]["sample_id"]
    else:
        rows[1]["text"] = rows[0]["text"]
        rows[1]["text_sha256"] = rows[0]["text_sha256"]
    with pytest.raises(
        c.Claim60Error, match="ROW_ID" if kind == "id" else "DUPLICATE_TEXT_SHA"
    ):
        derived(rows)


@pytest.mark.parametrize(
    "raw,code",
    [
        (b'{"a":1,"a":2}\n', "DUPLICATE_KEY"),
        (b'{"a":{"x":0,"x":1}}\n', "DUPLICATE_KEY"),
        (b'{"a":NaN}\n', "NONFINITE"),
        (b'{"a":[1e999]}\n', "NONFINITE"),
        (b'{"a":{"b":-1e999}}\n', "NONFINITE"),
        (b'{"a":"\\ud800"}\n', "UNICODE_INVALID"),
        (b'{"a":"\xff"}\n', "JSON_INVALID"),
        (b"{}\r\n", "UTF8_LF_REQUIRED"),
        (b"\xef\xbb\xbf{}\n", "UTF8_LF_REQUIRED"),
        (b"{}", "UTF8_LF_REQUIRED"),
        (b"{\n", "JSON_INVALID"),
    ],
)
def test_json(raw, code):
    with pytest.raises(c.Claim60Error, match=code):
        c.strict_json(raw)


def test_frozen_identity_rejects_all_fixture_bytes():
    raw = serialized(fixture_rows())
    with pytest.raises(c.Claim60Error, match="DATA_RAW_IDENTITY"):
        c.derive_frozen_mapping(raw)


def test_schema_shape_and_mapping_fixture_consistency():
    r = fixture_record()
    raw = c.canonical(r)
    assert c.validate_record_shape(raw, schema_bytes()) == r
    c._verify_mapping_record(r, derived(fixture_rows()))
    assert len(raw) < c.RECORD_LIMIT
    with pytest.raises(c.Claim60Error, match="DATA_RAW_IDENTITY"):
        c.validate_record_bytes(
            raw, serialized(fixture_rows()), schema_bytes(), record_sha256=c.sha(raw)
        )


@pytest.mark.parametrize("section", [None, "source", "authority", "scope", "mapping"])
@pytest.mark.parametrize("operation", ["add", "delete"])
def test_record_fields(section, operation):
    r = fixture_record()
    obj = (
        r
        if section is None
        else r["mapping"][0]
        if section == "mapping"
        else r[section]
    )
    if operation == "add":
        obj["optimizer_steps"] = 1
    else:
        obj.pop(next(iter(obj)))
    with pytest.raises(c.Claim60Error, match="FIELDS"):
        c.validate_record_shape(c.canonical(r), schema_bytes())


@pytest.mark.parametrize(
    "field",
    [
        "production_execution_authorized",
        "formal_metrics_authorized",
        "blind_material_access_authorized",
        "threshold_selection_authorized",
        "model_comparison_authorized",
        "generalization_claims_authorized",
        "public_redistribution_authorized",
    ],
)
@pytest.mark.parametrize("value,code", [(True, "VALUE"), (0, "TYPE")])
def test_scope_permissions(field, value, code):
    r = fixture_record()
    r["scope"][field] = value
    with pytest.raises(c.Claim60Error, match=code + ":\\$.scope." + field):
        c.validate_record_shape(c.canonical(r), schema_bytes())


@pytest.mark.parametrize("review", ["content_review", "label_use_review"])
@pytest.mark.parametrize(
    "field", ["commit", "path", "git_blob_size_bytes", "git_blob_sha256"]
)
def test_authority(review, field):
    r = fixture_record()
    obj = r["authority"][review]
    obj[field] = obj[field] + 1 if type(obj[field]) is int else "wrong"
    with pytest.raises(c.Claim60Error, match="VALUE"):
        c.validate_record_shape(c.canonical(r), schema_bytes())


@pytest.mark.parametrize(
    "kind,code",
    [
        ("reorder", "VALUE"),
        ("labels", "VALUE"),
        ("vector", "VALUE"),
        ("bool", "TYPE"),
        ("ordinal", "TYPE"),
        ("rowsha", "VALUE"),
        ("digest", "VALUE"),
    ],
)
def test_mapping_rebound_variants(kind, code):
    r = fixture_record()
    if kind == "reorder":
        r["mapping"].reverse()
    elif kind == "labels":
        r["mapping"][1]["proposed_labels"].reverse()
    elif kind == "vector":
        r["mapping"][0]["label_vector"][0] = 0
    elif kind == "bool":
        r["mapping"][0]["label_vector"][0] = True
    elif kind == "ordinal":
        r["mapping"][0]["ordinal"] = 1.0
    elif kind == "rowsha":
        r["mapping"][0]["source_row_raw_sha256"] = "a" * 64
    else:
        r["mapping_sha256"] = "a" * 64
    if kind != "digest":
        r["mapping_sha256"] = c.sha(c.MAP_DOMAIN + c.canonical(r["mapping"]))
    with pytest.raises(c.Claim60Error, match=code):
        c._verify_mapping_record(r, derived(fixture_rows()))


def test_noncanonical_even_semantically_equal():
    raw = (json.dumps(fixture_record(), ensure_ascii=False) + "\n").encode()
    with pytest.raises(c.Claim60Error, match="RECORD_NONCANONICAL"):
        c.validate_record_shape(raw, schema_bytes())


def test_limits_and_schema_raw():
    with pytest.raises(c.Claim60Error, match="SIZE_LIMIT"):
        c.strict_json(b"x" * (c.RECORD_LIMIT + 1))
    with pytest.raises(c.Claim60Error, match="SCHEMA_RAW_IDENTITY"):
        c.validate_record_shape(b"{}\n", schema_bytes() + b"\n")
