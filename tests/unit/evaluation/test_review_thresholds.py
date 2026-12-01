from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from scripts.diagnose_review_thresholds import main
from src.evaluation.review_thresholds import (
    ReviewScoreObservation,
    build_review_threshold_diagnostics,
)


def observation(
    sample: str,
    score: float | None,
    *,
    label: str = "normal",
    split: str = "validation",
    cohort: str = "routine",
    group: str | None = None,
) -> ReviewScoreObservation:
    return ReviewScoreObservation.model_validate(
        {
            "schema_version": "1.0",
            "sample_id": sample,
            "group_id": group or sample,
            "split": split,
            "source_domain": "synthetic",
            "diagnostic_label": label,
            "cohort": cohort,
            "score": score,
            "model_revision": "fixture_only",
            "score_version": "uncalibrated_fixture_v1",
            "dataset_version": "threshold_contract_fixture_v1",
        }
    )


def rows() -> tuple[ReviewScoreObservation, ...]:
    return (
        observation("v_normal", 0.1),
        observation("v_promotion", 0.4, cohort="normal_promotion"),
        observation("v_anomalous", 0.65, label="anomalous"),
        observation("t_normal", 0.6, split="test"),
        observation("t_promotion", 0.2, split="test", cohort="normal_promotion"),
        observation("t_anomalous", 0.9, split="test", label="anomalous"),
    )


def test_validation_only_selection_and_nonformal_boundary() -> None:
    report = build_review_threshold_diagnostics(rows())
    assert report["candidate_threshold"] == 0.5
    assert report["test_at_candidate"]["overall"]["false_positive_rate"] == 0.5
    assert report["test_at_candidate"]["normal_promotion"]["false_positive_rate"] == 0.0
    assert report["formal_metric_status"] == "blocked"
    assert report["runtime_threshold_changed"] is False
    changed_test = tuple(
        row.model_copy(update={"score": 0.0}) if row.split == "test" else row
        for row in rows()
    )
    assert (
        build_review_threshold_diagnostics(changed_test)["candidate_threshold"] == 0.5
    )


def test_normal_promotion_constraint_cannot_be_hidden_by_overall_fpr() -> None:
    data = tuple(observation(f"normal_{n}", 0.1) for n in range(9)) + (
        observation("promotion", 0.6, cohort="normal_promotion"),
        observation("anomalous", 0.8, label="anomalous"),
    )
    report = build_review_threshold_diagnostics(data, max_validation_fpr=0.2)
    assert report["candidate_threshold"] == 0.75
    assert (
        report["validation_candidates"][1]["validation"]["false_positive_rate"] == 0.1
    )
    assert report["validation_candidates"][1]["eligible"] is False


@pytest.mark.parametrize("remove", ["v_promotion", "v_anomalous", "v_normal"])
def test_missing_validation_cohort_or_class_fails_closed(remove: str) -> None:
    data = tuple(row for row in rows() if row.sample_id != remove)
    if remove == "v_normal":
        data = tuple(row for row in data if row.sample_id != "v_promotion")
    report = build_review_threshold_diagnostics(data)
    assert report["selection_status"] == "blocked"
    assert report["candidate_threshold"] is None
    assert report["test_at_candidate"] is None


def test_abstentions_and_indeterminate_do_not_become_true_negatives() -> None:
    data = rows() + (
        observation("missing", None, split="test"),
        observation("unknown", 0.99, split="test", label="indeterminate"),
    )
    metrics = build_review_threshold_diagnostics(data)["test_at_candidate"]["overall"]
    assert metrics["abstention_count"] == 1
    assert metrics["indeterminate_count"] == 1
    assert metrics["coverage"] == 0.75
    assert metrics["tn"] == 1 and metrics["fp"] == 1
    assert metrics["false_positive_rate"] == 0.5
    assert metrics["flag_rate_over_all_normal"] == 1 / 3
    blocked = build_review_threshold_diagnostics(
        rows() + (observation("missing_v", None),)
    )
    assert blocked["selection_status"] == "blocked"


def test_empty_test_denominators_remain_null() -> None:
    report = build_review_threshold_diagnostics(
        tuple(row for row in rows() if row.split == "validation")
    )
    assert report["test_at_candidate"]["overall"]["false_positive_rate"] is None
    assert (
        report["test_at_candidate"]["normal_promotion"]["false_positive_rate"] is None
    )


@pytest.mark.parametrize(
    "kind", ["leakage", "duplicate", "revision", "version", "dataset", "empty"]
)
def test_incompatible_inputs_are_rejected(kind: str) -> None:
    data = rows()
    if kind == "leakage":
        data += (observation("leaked", 0.1, split="test", group="v_normal"),)
    elif kind == "duplicate":
        data += (data[0],)
    elif kind in {"revision", "version", "dataset"}:
        field = {
            "revision": "model_revision",
            "version": "score_version",
            "dataset": "dataset_version",
        }[kind]
        data = (data[0].model_copy(update={field: "different"}),) + data[1:]
    else:
        data = ()
    with pytest.raises(ValueError):
        build_review_threshold_diagnostics(data)


@pytest.mark.parametrize("threshold", [float("nan"), float("inf"), -0.1, 1.1, True])
def test_invalid_thresholds_are_rejected(threshold: float) -> None:
    with pytest.raises(ValueError):
        build_review_threshold_diagnostics(rows(), thresholds=(threshold,))
    with pytest.raises(ValueError):
        build_review_threshold_diagnostics(rows(), max_validation_fpr=threshold)


@pytest.mark.parametrize("score", [float("nan"), float("inf"), -0.1, 1.1, True])
def test_invalid_scores_are_rejected(score: float) -> None:
    with pytest.raises(ValidationError):
        observation("bad", score)


def test_promotion_label_cannot_be_anomalous() -> None:
    with pytest.raises(ValidationError):
        observation("bad", 0.1, label="anomalous", cohort="normal_promotion")


def test_tie_break_and_threshold_equality_are_deterministic() -> None:
    report = build_review_threshold_diagnostics(rows(), thresholds=(0.5, 0.6, 0.5))
    assert report["candidate_threshold"] == 0.6
    assert len(report["validation_candidates"]) == 2
    assert report["test_at_candidate"]["overall"]["fp"] == 1


def test_empty_grid_and_no_feasible_cap_do_not_recommend_threshold() -> None:
    with pytest.raises(ValueError):
        build_review_threshold_diagnostics(rows(), thresholds=())
    data = tuple(row.model_copy(update={"score": 1.0}) for row in rows())
    report = build_review_threshold_diagnostics(data, thresholds=(1.0,))
    assert report["selection_status"] == "blocked"
    assert report["candidate_threshold"] is None


def test_cli_hashes_same_input_and_preserves_existing_output_on_bad_input(
    tmp_path: Path,
) -> None:
    source, output = tmp_path / "scores.jsonl", tmp_path / "report.json"
    raw = (
        "\ufeff" + "\n".join(row.model_dump_json() for row in rows()) + "\n"
    ).encode()
    source.write_bytes(raw)
    assert main(["--scores", str(source), "--output", str(output)]) == 0
    report = json.loads(output.read_bytes())
    assert report["score_input_sha256"] == hashlib.sha256(raw).hexdigest()
    assert report["candidate_threshold"] == 0.5
    saved = output.read_bytes()
    with pytest.raises(FileExistsError):
        main(["--scores", str(source), "--output", str(output)])
    source.write_bytes(b"{}")
    with pytest.raises(ValueError, match="line 1"):
        main(["--scores", str(source), "--output", str(output), "--overwrite"])
    assert output.read_bytes() == saved
    assert not list(tmp_path.glob("*.publishing.claim"))
    with pytest.raises(ValueError, match="must be a file"):
        main(["--scores", str(source), "--output", str(tmp_path), "--overwrite"])
