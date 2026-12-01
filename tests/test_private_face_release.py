"""Release materialization cannot widen use or substitute mutable source bytes."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.prepare_private_face_dataset import build
from scripts.prepare_private_face_release import prepare, verify, write_payload
from tests.test_private_face_dataset import fixture


def setup(root: Path) -> tuple[Path, dict[str, object]]:
    plan, source = fixture(root)
    prepared = root / "prepared"
    build(plan, [source], prepared)
    anchor = json.loads((root / "independent_anchor.json").read_bytes())
    return prepared, anchor


def test_release_keeps_governance_and_non_admission(tmp_path: Path) -> None:
    root, anchor = setup(tmp_path)
    with patch(
        "scripts.validate_private_face_dataset.load_anchor", return_value=anchor
    ):
        receipt = prepare(root, tmp_path / "release", "fixture_v1")
        assert verify(tmp_path / "release", "fixture_v1") == receipt
    assert receipt["consumer_authorized"] is False
    assert receipt["formal_new_cases"] == 0
    assert receipt["formal_metric_eligible"] is False
    assert receipt["training_started"] is False
    assert len(receipt["files"]) == 123
    assert (tmp_path / "release/dataset/governance.json").read_bytes() == (
        root / "governance.json"
    ).read_bytes()
    assert (
        receipt["contract_review_scope"]
        == "validator_only_not_new_release_tool_approval"
    )


@pytest.mark.parametrize(
    "target", ["manifest.jsonl", "receipt.json", "governance.json", "case", "image"]
)
def test_source_change_during_copy_rejected(tmp_path: Path, target: str) -> None:
    root, anchor = setup(tmp_path)
    output = tmp_path / "release"
    changed = False
    if target in {"case", "image"}:
        suffix = "case.json" if target == "case" else "image.png"
        target = f"cases/{json.loads((root / 'governance.json').read_bytes())['case_provenance'][0]['case_id']}/{suffix}"

    def mutate(path: Path, payload: bytes) -> None:
        nonlocal changed
        write_payload(path, payload)
        if not changed:
            (root / target).write_bytes((root / target).read_bytes() + b" ")
            changed = True

    with (
        patch("scripts.validate_private_face_dataset.load_anchor", return_value=anchor),
        patch("scripts.prepare_private_face_release.write_payload", side_effect=mutate),
        pytest.raises(ValueError, match="DATASET_(IDENTITY|BYTES)_CHANGED"),
    ):
        prepare(root, output, "fixture_v1")
    assert not (output / "candidate_receipt.json").exists()


def test_existing_destination_not_overwritten(tmp_path: Path) -> None:
    output = tmp_path / "existing"
    output.mkdir()
    (output / "sentinel").write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        prepare(tmp_path / "absent", output, "fixture_v1")
    assert (output / "sentinel").read_bytes() == b"keep"


def test_unsafe_version_rejected_before_writes(tmp_path: Path) -> None:
    output = tmp_path / "release"
    with pytest.raises(ValueError, match="VERSION_UNSAFE"):
        prepare(tmp_path / "absent", output, "../unsafe")
    assert not output.exists()


def test_completion_receipt_cannot_change_before_success(tmp_path: Path) -> None:
    root, anchor = setup(tmp_path)

    def mutate_receipt(path: Path, payload: bytes) -> None:
        write_payload(path, payload)
        if path.name == "candidate_receipt.json":
            altered = json.loads(payload)
            altered["consumer_authorized"] = True
            path.write_bytes(json.dumps(altered).encode("utf-8"))

    with (
        patch("scripts.validate_private_face_dataset.load_anchor", return_value=anchor),
        patch(
            "scripts.prepare_private_face_release.write_payload",
            side_effect=mutate_receipt,
        ),
        pytest.raises(ValueError, match="RELEASE_FINAL_RECEIPT_CHANGED"),
    ):
        prepare(root, tmp_path / "release", "fixture_v1")


@pytest.mark.parametrize(
    "field",
    [
        "consumer_authorized",
        "formal_metric_eligible",
        "contract_review_sha",
        "data_version",
        "files",
    ],
)
def test_recomputed_candidate_receipt_cannot_widen_boundary(
    tmp_path: Path, field: str
) -> None:
    root, anchor = setup(tmp_path)
    output = tmp_path / "release"
    with patch(
        "scripts.validate_private_face_dataset.load_anchor", return_value=anchor
    ):
        prepare(root, output, "fixture_v1")
        path = output / "candidate_receipt.json"
        receipt = json.loads(path.read_bytes())
        receipt[field] = (
            True
            if field in {"consumer_authorized", "formal_metric_eligible"}
            else {}
            if field == "files"
            else "changed"
        )
        path.write_bytes(json.dumps(receipt).encode("utf-8"))
        with pytest.raises(ValueError, match="RELEASE_FINAL_RECEIPT_CHANGED"):
            verify(output, "fixture_v1")
