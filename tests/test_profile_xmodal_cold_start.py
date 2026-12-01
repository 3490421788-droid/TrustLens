from scripts.profile_xmodal_cold_start import summarize_measurements


def test_summarize_measurements_reports_interpolated_percentiles() -> None:
    summary = summarize_measurements([10.0, 20.0, 30.0, 40.0])

    assert summary == {
        "count": 4,
        "min_ms": 10.0,
        "p50_ms": 25.0,
        "p95_ms": 38.5,
        "max_ms": 40.0,
    }
