from __future__ import annotations

import json
from pathlib import Path

from scripts.export_json_schemas import export_json_schemas

EXPECTED_FILES = {
    "case.schema.json": "Case",
    "evidence.schema.json": "Evidence",
    "report.schema.json": "Report",
    "run.schema.json": "Run",
    "dataset_manifest.schema.json": "DatasetManifest",
    "evaluation_ground_truth.schema.json": "EvaluationGroundTruth",
}
COMMITTED_SCHEMA_DIR = Path(__file__).parents[3] / "src" / "schemas" / "json_schema"


def read_directory(path: Path) -> dict[str, bytes]:
    return {item.name: item.read_bytes() for item in sorted(path.iterdir())}


def test_exports_parseable_named_schemas(tmp_path: Path) -> None:
    written = export_json_schemas(tmp_path)

    assert {path.name for path in written} == set(EXPECTED_FILES)
    for path in written:
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["title"] == EXPECTED_FILES[path.name]


def test_export_is_deterministic(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"

    export_json_schemas(first)
    export_json_schemas(second)

    assert read_directory(first) == read_directory(second)


def test_evidence_schema_exports_1_1_contract(tmp_path: Path) -> None:
    export_json_schemas(tmp_path)
    evidence = json.loads((tmp_path / "evidence.schema.json").read_text("utf-8"))
    serialized = json.dumps(evidence, ensure_ascii=False)

    assert evidence["properties"]["schema_version"]["const"] == "1.1"
    assert '"artifacts"' in serialized
    assert '"mask_artifact_id"' in serialized
    assert '"artifact_sha256"' not in serialized
    assert '"mask_path"' not in serialized

    transform_items = evidence["$defs"]["Localization"]["properties"][
        "transform_chain"
    ]["items"]
    assert transform_items["discriminator"]["propertyName"] == "operation"


def test_non_evidence_schemas_remain_at_1_0(tmp_path: Path) -> None:
    export_json_schemas(tmp_path)

    for filename in EXPECTED_FILES.keys() - {
        "evidence.schema.json",
        "evaluation_ground_truth.schema.json",
    }:
        payload = json.loads((tmp_path / filename).read_text("utf-8"))
        assert payload["properties"]["schema_version"] == {
            "$ref": "#/$defs/SchemaVersion"
        }
        assert payload["$defs"]["SchemaVersion"]["enum"] == ["1.0"]

    evaluation = json.loads(
        (tmp_path / "evaluation_ground_truth.schema.json").read_text("utf-8")
    )
    assert evaluation["properties"]["schema_version"]["const"] == "1.0"


def test_committed_schemas_match_fresh_export(tmp_path: Path) -> None:
    export_json_schemas(tmp_path)

    assert read_directory(COMMITTED_SCHEMA_DIR) == read_directory(tmp_path)
