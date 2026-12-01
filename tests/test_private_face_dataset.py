import hashlib
import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from PIL import Image

from scripts.face_dataset_anchors import anchor_row
from scripts.prepare_face_dataset_contract_handoff import prepare as prepare_handoff
from scripts.prepare_private_face_dataset import build
from scripts.validate_private_face_dataset import (
    expected_plan,
)
from scripts.validate_private_face_dataset import (
    inspect as inspect_dataset,
)
from src.evaluation.readiness import build_evaluation_report


def inspect(root: Path, plan: dict[str, Any]) -> dict[str, Any]:
    anchor = json.loads(
        (root.parent / "independent_anchor.json").read_text(encoding="utf-8")
    )
    with patch(
        "scripts.validate_private_face_dataset.load_anchor", return_value=anchor
    ):
        return inspect_dataset(root, plan)


def prepare_contract(root: Path, sources: list[Path], output: Path) -> None:
    anchor = json.loads(
        (root.parent / "independent_anchor.json").read_text(encoding="utf-8")
    )
    with patch(
        "scripts.validate_private_face_dataset.load_anchor", return_value=anchor
    ):
        prepare_handoff(root, sources, output)


def fixture(root: Path) -> tuple[dict[str, Any], Path]:
    plan = expected_plan()
    source = root / "source"
    for i, row in enumerate(plan["cases"]):
        directory = source / row["case_id"]
        directory.mkdir(parents=True)
        path = directory / "image.png"
        Image.new("RGB", (4, 3), (i, 0, 0)).save(path)
        case = {
            "schema_version": "1.0",
            "case_id": row["case_id"],
            "source_type": "private_volunteer_collection",
            "post": {
                "content": "Neutral fixture text, not product efficacy evidence.",
                "images": [
                    {
                        "image_id": "img_01",
                        "path": "image.png",
                        "role": "primary",
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    }
                ],
            },
            "comments": [],
            "metadata": {
                "platform": "private_collection",
                "product_name": None,
                "ingested_at": "2026-09-14T00:00:00+08:00",
                "remediation_version": "fixture",
                "review_status": "historical_pending",
                "formal_admission": False,
            },
        }
        (directory / "case.json").write_text(json.dumps(case), encoding="utf-8")
    anchor = {
        "cases": {
            row["case_id"]: anchor_row(
                (source / row["case_id"] / "case.json").read_bytes()
            )
            for row in plan["cases"]
        }
    }
    (root / "independent_anchor.json").write_text(json.dumps(anchor), encoding="utf-8")
    return plan, source


def test_round_trip_and_metadata_history_preserved(tmp_path: Path) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    result = build(plan, [source], root)
    checked = inspect(root, plan)
    assert checked["formal_new_cases"] == 0
    assert checked["formal_metric_eligible"] is False
    assert result["image_count"] == 40
    governance = json.loads((root / "governance.json").read_text(encoding="utf-8"))
    assert (
        governance["case_provenance"][0]["metadata_extensions_preserved"][
            "remediation_version"
        ]
        == "fixture"
    )
    for path in (root / "cases").glob("*/case.json"):
        assert b"\r\n" not in path.read_bytes()
    readiness = build_evaluation_report(
        manifest_path=root / "manifest.jsonl",
        dataset_root=root,
        snapshot_paths=(),
        artifact_root=root,
    )
    gates = readiness["formal_metric_gates"]
    assert all(gate["status"] == "blocked" for gate in gates.values())
    assert "全合成" not in gates["domain_generalization_claim"]["reason"]


def test_missing_sidecar_rejected(tmp_path: Path) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    (root / "governance.json").unlink()
    with pytest.raises(FileNotFoundError):
        inspect(root, plan)


def test_widened_uses_rejected_even_with_updated_checksum(tmp_path: Path) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    path = root / "governance.json"
    governance = json.loads(path.read_text(encoding="utf-8"))
    governance["plan"]["cases"][0]["allowed_uses"].append("formal_metrics")
    path.write_text(json.dumps(governance), encoding="utf-8")
    receipt_path = root / "receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["governance_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    with pytest.raises(ValueError, match="INDEPENDENT_DECISIONS"):
        inspect(root, plan)


def test_metric_eligible_plan_rejected_before_copy(tmp_path: Path) -> None:
    plan, source = fixture(tmp_path)
    plan["cases"][0]["formal_metric_eligible"] = True
    with pytest.raises(ValueError, match="GOVERNANCE_BOUNDARY"):
        build(plan, [source], tmp_path / "prepared")
    assert not (tmp_path / "prepared").exists()


def test_contract_handoff_omits_images_and_preserves_source_bytes(
    tmp_path: Path,
) -> None:
    plan, source = fixture(tmp_path)
    root, output = tmp_path / "prepared", tmp_path / "handoff"
    build(plan, [source], root)
    prepare_contract(root, [source], output)
    assert len(list(output.rglob("*.json"))) == 122
    assert not list(output.rglob("*.png"))
    case_id = plan["cases"][0]["case_id"]
    assert (output / "source_case_json" / case_id / "case.json").read_bytes() == (
        source / case_id / "case.json"
    ).read_bytes()


def test_contract_handoff_rejects_changed_source_case(tmp_path: Path) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    path = source / plan["cases"][0]["case_id"] / "case.json"
    path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="FROZEN_SOURCE_CASE_CHANGED"):
        prepare_contract(root, [source], tmp_path / "handoff")
