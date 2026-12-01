from __future__ import annotations

from scripts.run_aide_variant_matrix import summarize_observations


def test_summarize_observations_groups_operations_and_failures() -> None:
    observations = [
        {
            "operation": "jpeg_q60",
            "status": "completed",
            "latency_ms": 10.0,
            "absolute_raw_score_drift": 0.1,
            "raw_output_fingerprint": "one",
        },
        {
            "operation": "jpeg_q60",
            "status": "completed",
            "latency_ms": 20.0,
            "absolute_raw_score_drift": 0.2,
            "raw_output_fingerprint": "two",
        },
        {
            "operation": "watermark_overlay",
            "status": "failed",
        },
    ]

    summary = summarize_observations(observations)

    assert summary["requested"] == 3
    assert summary["completed"] == 2
    assert summary["failure_rate"] == 0.333333
    assert summary["output_fingerprint_count"] == 2
    jpeg = summary["operations"][0]
    assert jpeg["operation"] == "jpeg_q60"
    assert jpeg["latency_ms"]["p50"] == 15.0
    assert jpeg["absolute_raw_score_drift"]["p95"] == 0.195
