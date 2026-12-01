"""Regression probes for mutable-directory races and unregistered payloads."""

from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.prepare_private_face_dataset import build
from scripts.private_dataset_snapshot import DatasetSnapshot
from src.demo.image_release import inspect_release_image
from tests.test_private_face_dataset import fixture, inspect


@pytest.mark.parametrize(
    "target", ["case", "manifest", "image", "governance", "receipt", "source"]
)
def test_mutation_during_frozen_validation_rejected(
    tmp_path: Path, target: str
) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    case_id = plan["cases"][0]["case_id"]
    names = {
        "case": f"cases/{case_id}/case.json",
        "source": f"source_cases/{case_id}/case.json",
        "image": f"cases/{case_id}/image.png",
        "manifest": "manifest.jsonl",
        "governance": "governance.json",
        "receipt": "receipt.json",
    }
    changed = False

    def probe(payload: bytes, suffix: str) -> object:
        nonlocal changed
        if not changed:
            path = root / names[target]
            path.write_bytes(path.read_bytes() + b" ")
            changed = True
        return inspect_release_image(payload, suffix)

    with (
        patch(
            "scripts.validate_private_face_dataset.inspect_release_image",
            side_effect=probe,
        ),
        pytest.raises(ValueError, match="DATASET_(IDENTITY|BYTES)_CHANGED"),
    ):
        inspect(root, plan)


@pytest.mark.parametrize(
    "name", ["cases/extra/case.json", "cases/real_001/extra.png", "extra.txt", "empty"]
)
@pytest.mark.parametrize("late", [False, True])
def test_extra_members_rejected(tmp_path: Path, name: str, late: bool) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)

    def add() -> None:
        relative = name.replace("real_001", plan["cases"][0]["case_id"])
        path = root / relative
        if name == "empty":
            path.mkdir()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"extra")

    original = DatasetSnapshot.assert_unchanged

    def final(snapshot: DatasetSnapshot) -> None:
        add()
        original(snapshot)

    if not late:
        add()
    with (
        patch.object(DatasetSnapshot, "assert_unchanged", final if late else original),
        pytest.raises(
            ValueError, match="DATASET_(EXACT_MEMBER_SET_MISMATCH|IDENTITY_CHANGED)"
        ),
    ):
        inspect(root, plan)


def test_hardlink_rejected(tmp_path: Path) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    (tmp_path / "linked.json").hardlink_to(root / "receipt.json")
    with pytest.raises(ValueError, match="HARDLINK"):
        inspect(root, plan)


def test_snapshot_mapping_immutable(tmp_path: Path) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    snapshot = DatasetSnapshot.capture(root)
    with pytest.raises(TypeError):
        snapshot.payloads["receipt.json"] = b"changed"  # type: ignore[index]


@pytest.mark.parametrize("target", ["receipt.json", "case.json", "image.png"])
def test_missing_registered_member_rejected(tmp_path: Path, target: str) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    path = (
        root / target
        if target == "receipt.json"
        else root / "cases" / plan["cases"][0]["case_id"] / target
    )
    path.unlink()
    with pytest.raises(FileNotFoundError):
        inspect(root, plan)


def test_replacement_with_identical_bytes_rejected(tmp_path: Path) -> None:
    plan, source = fixture(tmp_path)
    root = tmp_path / "prepared"
    build(plan, [source], root)
    original = DatasetSnapshot.assert_unchanged

    def replace(snapshot: DatasetSnapshot) -> None:
        path = root / "receipt.json"
        replacement = tmp_path / "replacement.json"
        replacement.write_bytes(path.read_bytes())
        replacement.replace(path)
        original(snapshot)

    with (
        patch.object(DatasetSnapshot, "assert_unchanged", replace),
        pytest.raises(ValueError, match="DATASET_IDENTITY_CHANGED"),
    ):
        inspect(root, plan)
