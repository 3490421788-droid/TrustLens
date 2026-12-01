from __future__ import annotations

from scripts.build_review_stress_case import _comments


def test_stress_comments_are_deterministic_and_traceable() -> None:
    first = _comments(1000)
    second = _comments(1000)

    assert first == second
    assert len(first) == 1000
    assert len({row["comment_id"] for row in first}) == 1000
    assert len({row["account_id_hash"] for row in first}) == 1000
    assert sum(not str(row["text"]).startswith("独立体验记录") for row in first) == 200
