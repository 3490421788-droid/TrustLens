"""Synthetic-only tests for the disabled CPU state-dict diagnostic."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

import scripts.diagnose_claim_type_model_state as diagnostic
from scripts.diagnose_claim_type_model_state import ClaimStateDiagnosticError


def meta(shape: list[int], dtype: str = "torch.float32") -> dict[str, object]:
    return {"shape": shape, "dtype": dtype}


def write_activation(path: Path) -> str:
    from scripts.validate_claim_type_state_dict_diagnostic_proposal import (
        PROPOSAL_SHA256,
    )

    value = {
        "schema_version": "claim_type_state_dict_diagnostic_activation_v1",
        "proposal_sha256": PROPOSAL_SHA256,
        "tool_sha256": hashlib.sha256(
            Path(diagnostic.__file__).read_bytes()
        ).hexdigest(),
        "model_lock_sha256": diagnostic.backend.MODEL_LOCK_SHA256,
        "device": "cpu",
        "max_attempts": 1,
        "execution_authorized": True,
    }
    payload = (json.dumps(value, sort_keys=True) + "\n").encode("utf-8")
    path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


class FakeTensor:
    def __init__(self, shape: tuple[int, ...], dtype: str = "torch.float32") -> None:
        self.shape = shape
        self.dtype = dtype


class FakeModel:
    def state_dict(self) -> dict[str, FakeTensor]:
        return {"encoder.weight": FakeTensor((2, 3))}


def fake_dependencies() -> tuple[object, object, object]:
    torch = SimpleNamespace(
        load=lambda *_args, **_kwargs: {
            "encoder.weight": FakeTensor((2, 3)),
            "extra.bias": FakeTensor((1,)),
        }
    )
    auto_config = SimpleNamespace(for_model=lambda *_args, **_kwargs: SimpleNamespace())
    auto_model = SimpleNamespace(from_config=lambda _config: FakeModel())
    return torch, auto_config, auto_model


def test_synthetic_metadata_diff_is_sorted_and_value_free() -> None:
    report = diagnostic.compare_state_dict_metadata(
        {
            "encoder.weight": meta([2, 3]),
            "classifier.weight": meta([5, 8]),
            "missing.bias": meta([5]),
        },
        {
            "encoder.weight": meta([2, 3]),
            "classifier.weight": meta([6, 8], "torch.float16"),
            "unexpected.weight": meta([1]),
        },
    )

    assert report["missing_keys"] == ["missing.bias"]
    assert report["unexpected_keys"] == ["unexpected.weight"]
    assert report["shape_dtype_mismatches"] == [
        {
            "key": "classifier.weight",
            "expected_shape": [5, 8],
            "checkpoint_shape": [6, 8],
            "expected_dtype": "torch.float32",
            "checkpoint_dtype": "torch.float16",
        }
    ]
    encoded = str(report).lower()
    assert "tensor(" not in encoded
    assert report["tensor_values_output"] is False


@pytest.mark.parametrize(
    "metadata",
    [
        [],
        {"x": {"shape": [1]}},
        {"x": {"shape": [True], "dtype": "torch.float32"}},
        {"x": {"shape": [-1], "dtype": "torch.float32"}},
        {"x": {"shape": [1], "dtype": ""}},
        {"": {"shape": [1], "dtype": "torch.float32"}},
    ],
)
def test_invalid_synthetic_metadata_fails_closed(metadata: object) -> None:
    with pytest.raises(ClaimStateDiagnosticError):
        diagnostic.compare_state_dict_metadata(metadata, {})


def test_real_entrypoint_rejects_before_any_access(tmp_path, monkeypatch) -> None:
    touched = []
    monkeypatch.setattr(
        diagnostic,
        "_read_exact_json",
        lambda *_args: touched.append("proposal_or_activation"),
    )
    monkeypatch.setattr(
        diagnostic.backend,
        "_load_owned_model_bytes",
        lambda *_args: touched.append("model"),
    )
    monkeypatch.setattr(
        diagnostic,
        "_load_cpu_dependencies",
        lambda: touched.append("dependencies"),
    )

    with pytest.raises(
        ClaimStateDiagnosticError, match="DIAGNOSTIC_EXECUTION_NOT_AUTHORIZED"
    ):
        diagnostic.execute_cpu_diagnostic(
            Path("missing-proposal"),
            Path("missing-activation"),
            Path("missing-model"),
            Path("missing-lock"),
            tmp_path / "result.json",
        )

    assert touched == []
    assert not (tmp_path / "result.json").exists()


def test_production_diagnostic_activation_remains_unset() -> None:
    assert diagnostic.FROZEN_DIAGNOSTIC_ACTIVATION_SHA256 is None


def test_synthetic_activated_happy_path_uses_persistent_attempt(
    tmp_path, monkeypatch
) -> None:
    activation_path = tmp_path / "activation.json"
    activation_sha = write_activation(activation_path)
    monkeypatch.setattr(
        diagnostic, "FROZEN_DIAGNOSTIC_ACTIVATION_SHA256", activation_sha
    )
    monkeypatch.setattr(diagnostic, "DEFAULT_ATTEMPT_STATE_ROOT", tmp_path / "attempts")
    monkeypatch.setattr(
        diagnostic.backend,
        "_load_owned_model_bytes",
        lambda *_args: SimpleNamespace(
            files={
                "config.json": b'{"model_type":"bert"}',
                "pytorch_model.bin": b"synthetic-not-real-weights",
            }
        ),
    )
    monkeypatch.setattr(diagnostic, "_load_cpu_dependencies", fake_dependencies)

    output = tmp_path / "result.json"
    report = diagnostic.execute_cpu_diagnostic(
        Path("configs/experiments/claim_type_state_dict_cpu_diagnostic.proposal.json"),
        activation_path,
        Path("synthetic-model"),
        Path("synthetic-lock"),
        output,
    )

    assert report["status"] == "DIAGNOSTIC_COMPLETE"
    assert report["unexpected_keys"] == ["extra.bias"]
    assert output.is_file()
    receipt = tmp_path / "attempts" / f"{activation_sha}.consumed.json"
    assert json.loads(receipt.read_text(encoding="utf-8"))["max_attempts"] == 1


def test_failed_attempt_is_consumed_and_output_change_cannot_replay(
    tmp_path, monkeypatch
) -> None:
    activation_path = tmp_path / "activation.json"
    activation_sha = write_activation(activation_path)
    monkeypatch.setattr(
        diagnostic, "FROZEN_DIAGNOSTIC_ACTIVATION_SHA256", activation_sha
    )
    monkeypatch.setattr(diagnostic, "DEFAULT_ATTEMPT_STATE_ROOT", tmp_path / "attempts")
    model_reads = []

    def fail_model(*_args):
        model_reads.append("read")
        raise RuntimeError("synthetic model read failure")

    monkeypatch.setattr(diagnostic.backend, "_load_owned_model_bytes", fail_model)
    args = (
        Path("configs/experiments/claim_type_state_dict_cpu_diagnostic.proposal.json"),
        activation_path,
        Path("synthetic-model"),
        Path("synthetic-lock"),
    )
    with pytest.raises(RuntimeError, match="synthetic model read failure"):
        diagnostic.execute_cpu_diagnostic(*args, tmp_path / "first.json")
    with pytest.raises(ClaimStateDiagnosticError, match="ATTEMPT_ALREADY_CONSUMED"):
        diagnostic.execute_cpu_diagnostic(*args, tmp_path / "different-output.json")
    assert model_reads == ["read"]


def test_attempt_consumption_is_atomic_under_concurrency(tmp_path) -> None:
    activation_sha = "a" * 64

    def consume() -> str:
        try:
            diagnostic._consume_attempt_once(
                activation_sha, "b" * 64, tmp_path / "attempts"
            )
        except ClaimStateDiagnosticError as exc:
            return str(exc)
        return "CONSUMED"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _index: consume(), range(2)))
    assert sorted(outcomes) == ["CONSUMED", "DIAGNOSTIC_ATTEMPT_ALREADY_CONSUMED"]


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("max_attempts", True),
        ("max_attempts", 1.0),
        ("execution_authorized", 1),
        ("execution_authorized", 1.0),
    ],
)
def test_activation_strict_types_reject_bool_int_float_drift(
    tmp_path, field, replacement
) -> None:
    from scripts.validate_claim_type_state_dict_diagnostic_proposal import (
        PROPOSAL_SHA256,
    )

    value = {
        "schema_version": "claim_type_state_dict_diagnostic_activation_v1",
        "proposal_sha256": PROPOSAL_SHA256,
        "tool_sha256": hashlib.sha256(
            Path(diagnostic.__file__).read_bytes()
        ).hexdigest(),
        "model_lock_sha256": diagnostic.backend.MODEL_LOCK_SHA256,
        "device": "cpu",
        "max_attempts": 1,
        "execution_authorized": True,
    }
    value[field] = replacement
    with pytest.raises(ClaimStateDiagnosticError, match="CONTENT_MISMATCH"):
        diagnostic._validate_activation(value, PROPOSAL_SHA256)
