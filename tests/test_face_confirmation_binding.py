from pathlib import Path

import pytest

from scripts.prepare_face_confirmation_binding import bind


def fixtures(tmp_path: Path) -> tuple[list[dict], dict, dict]:
    photo = tmp_path / "photo.bin"
    photo.write_bytes(b"fixture")
    groups = [
        {
            "id": name,
            "batch": "fixture",
            "images": [{"url": "/image/000", "number": 1, "description": "fixture"}],
        }
        for name in ["old", "new"]
    ]
    answers = {
        name: {"person_code": "personA", "privacy_decision": "keep", "notes": ""}
        for name in ["old", "new"]
    }
    return groups, {"/image/000": photo}, answers


def test_same_person_bound_without_admission(tmp_path: Path) -> None:
    groups, assets, answers = fixtures(tmp_path)
    result = bind(groups, assets, answers)
    assert result["counts"]["user_declared_person_groups"] == 1
    assert result["groups"][0]["person_group"] == result["groups"][1]["person_group"]
    assert result["formal_admission"] is False
    assert result["split_frozen"] is False


def test_unknown_not_treated_as_distinct_people(tmp_path: Path) -> None:
    groups, assets, answers = fixtures(tmp_path)
    for answer in answers.values():
        answer["person_code"] = "未知"
    result = bind(groups, assets, answers)
    assert result["counts"]["user_declared_person_groups"] == 0
    assert result["counts"]["unresolved_groups"] == 2


def test_missing_group_rejected(tmp_path: Path) -> None:
    groups, assets, answers = fixtures(tmp_path)
    del answers["old"]
    with pytest.raises(ValueError, match="COVERAGE"):
        bind(groups, assets, answers)


def test_redaction_requires_scope_and_stays_pending(tmp_path: Path) -> None:
    groups, assets, answers = fixtures(tmp_path)
    answers["old"]["privacy_decision"] = "redact"
    with pytest.raises(ValueError, match="SCOPE"):
        bind(groups, assets, answers)
    answers["old"]["notes"] = "background text"
    result = bind(groups, assets, answers)
    assert result["groups"][0]["processing_status"] == "pending_derivative"
    assert result["counts"]["redaction_images"] == 1
