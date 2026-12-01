from copy import deepcopy

import pytest

from scripts.prepare_comment_admission_review import (
    EXPECTED_COLUMNS,
    connected_products,
    validate_candidates,
)


def candidate(comment_id: str, product_id: str, reviewer_ref: str) -> dict[str, str]:
    row = {name: "value" for name in EXPECTED_COLUMNS}
    row.update(
        comment_id=comment_id,
        product_id=product_id,
        reviewer_ref=reviewer_ref,
        source_url_canonical="https://example.com/item",
        label="",
        label_basis="unlabeled_real_review",
        permission_status="platform_permission_unverified",
        allowed_use="internal_competition_research_only",
    )
    return row


def exclusions() -> list[dict[str, str]]:
    rows = [
        {"comment_id": f"excluded_{index}", "reason": "normalized_exact_duplicate"}
        for index in range(12)
    ]
    rows.extend(
        {"comment_id": f"placeholder_{index}", "reason": "placeholder_without_review_content"}
        for index in range(3)
    )
    return rows


def candidates() -> list[dict[str, str]]:
    return [candidate(f"comment_{index}", "product_a", f"reviewer_{index:020x}") for index in range(835)]


def test_valid_unlabeled_candidates_pass() -> None:
    result = validate_candidates(EXPECTED_COLUMNS, candidates(), exclusions())
    assert result["candidate_rows"] == 835
    assert result["labels_present"] == 0


def test_prepopulated_label_is_rejected() -> None:
    rows = candidates()
    rows[0]["label"] = "normal"
    with pytest.raises(ValueError, match="LABEL_PREPOPULATED"):
        validate_candidates(EXPECTED_COLUMNS, rows, exclusions())


def test_raw_reviewer_identifier_is_rejected() -> None:
    rows = candidates()
    rows[0]["reviewer_ref"] = "visible-nickname"
    with pytest.raises(ValueError, match="REVIEWER_NOT_PSEUDONYMIZED"):
        validate_candidates(EXPECTED_COLUMNS, rows, exclusions())


def test_tracking_query_is_rejected() -> None:
    rows = candidates()
    rows[0]["source_url_canonical"] = "https://example.com/item?tracking=secret"
    with pytest.raises(ValueError, match="SOURCE_URL_NOT_CANONICAL"):
        validate_candidates(EXPECTED_COLUMNS, rows, exclusions())


def test_candidate_and_exclusion_overlap_is_rejected() -> None:
    excluded = exclusions()
    excluded[0]["comment_id"] = "comment_0"
    with pytest.raises(ValueError, match="CANDIDATE_EXCLUSION_OVERLAP"):
        validate_candidates(EXPECTED_COLUMNS, candidates(), excluded)


def test_connected_products_follows_shared_reviewers() -> None:
    rows = [
        candidate("one", "a", "reviewer_00000000000000000001"),
        candidate("two", "b", "reviewer_00000000000000000001"),
        candidate("three", "c", "reviewer_00000000000000000002"),
    ]
    assert connected_products(rows) == [["a", "b"], ["c"]]


def test_schema_drift_is_rejected() -> None:
    with pytest.raises(ValueError, match="CANDIDATE_SCHEMA_DRIFT"):
        validate_candidates(EXPECTED_COLUMNS[:-1], candidates(), exclusions())


def test_permission_drift_is_rejected() -> None:
    rows = deepcopy(candidates())
    rows[0]["allowed_use"] = "public"
    with pytest.raises(ValueError, match="ALLOWED_USE_DRIFT"):
        validate_candidates(EXPECTED_COLUMNS, rows, exclusions())
