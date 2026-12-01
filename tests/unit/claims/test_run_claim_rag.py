import json
from pathlib import Path

import pytest

from scripts import run_claim_rag


@pytest.mark.parametrize(
    ("runtime", "failure_code"),
    [
        ("missing_torch", "TORCH_DEPENDENCY_MISSING"),
        ("missing_cuda", "CUDA_UNAVAILABLE"),
    ],
)
def test_cli_records_runtime_failure_before_model_loading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, runtime: str, failure_code: str
) -> None:
    if runtime == "missing_torch":

        def missing_torch():
            raise ModuleNotFoundError(name="torch")

        monkeypatch.setattr(run_claim_rag, "_load_torch", missing_torch)
    else:

        class MissingCuda:
            @staticmethod
            def is_available() -> bool:
                return False

        class FakeTorch:
            cuda = MissingCuda()

        monkeypatch.setattr(run_claim_rag, "_load_torch", lambda: FakeTorch())

    output = tmp_path / "run.json"
    exit_code = run_claim_rag.main(
        [
            "--text",
            "连续使用7天，产品具有美白功效",
            "--model-root",
            str(tmp_path / "models"),
            "--output",
            str(output),
        ]
    )

    record = json.loads(output.read_text(encoding="utf-8"))
    assert exit_code == 2
    assert record["fallback_count"] == 2
    assert record["device"] == "unavailable"
    assert {result["failure_code"] for result in record["results"]} == {failure_code}
    assert all(result["status"] == "not_found" for result in record["results"])
    assert all(result["citations"] == [] for result in record["results"])
    assert len(record["result_fingerprint"]["sha256"]) == 64
    assert record["result_fingerprint"]["matches_expected"] is True


def test_cli_rejects_cross_machine_fingerprint_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class MissingCuda:
        @staticmethod
        def is_available() -> bool:
            return False

    class FakeTorch:
        cuda = MissingCuda()

    monkeypatch.setattr(run_claim_rag, "_load_torch", lambda: FakeTorch())
    output = tmp_path / "run.json"

    exit_code = run_claim_rag.main(
        [
            "--text",
            "产品具有美白功效",
            "--model-root",
            str(tmp_path / "models"),
            "--output",
            str(output),
            "--expected-result-fingerprint",
            "0" * 64,
        ]
    )

    record = json.loads(output.read_text(encoding="utf-8"))
    assert exit_code == 3
    assert record["result_fingerprint"]["matches_expected"] is False
