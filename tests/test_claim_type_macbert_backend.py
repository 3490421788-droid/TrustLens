"""MacBERT backend authorization and identity tests; no real training is run."""

import hashlib
import inspect
import json
from copy import deepcopy
from pathlib import Path

import pytest

import scripts.claim_type_macbert_backend as backend
from scripts.claim_type_macbert_backend import (
    DATASET_SHA256,
    LABELS,
    MacBertBackendError,
    execute_activated_two_sample_smoke,
    select_reviewed_examples,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROPOSAL = (
    PROJECT_ROOT
    / "configs/experiments/claim_type_two_sample_runtime_smoke.proposal.json"
)
ACTIVATION = (
    PROJECT_ROOT / "configs/experiments/claim_type_two_sample_execution_activation.json"
)


def row(sample_id: str, text: str, labels: list[str]) -> dict[str, object]:
    return {
        "sample_id": sample_id,
        "group_id": f"group_{sample_id}",
        "text": text,
        "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "target": {"start": 0, "end": len(text)},
        "proposed_labels": labels,
        "approved_labels": None,
        "review_status": "draft",
        "created_by_role": "member_b_assisted_draft",
        "reviewed_by_role": None,
        "approved_at": None,
        "dataset_version": "claim_type_development_pipeline_smoke_2026-09-15_v3",
        "dataset_role": "development_pipeline_smoke",
        "development_partition": "development",
        "split_proposal": None,
        "split_frozen": False,
        "template_family_id": "fixture",
        "source": {
            "source_type": "team_created_ai_assisted_synthetic_text",
            "generation_tool": "fixture",
            "exact_model_id": None,
            "exact_model_id_status": "not_exposed_to_execution_session",
            "recipe_version": "fixture",
            "external_text_copied": False,
            "human_responsibility": "fixture",
        },
        "license_or_permission": {
            "status": "project_owner_authorized_pending_independent_scope_review",
            "basis": "fixture",
            "allowed_uses": [
                "internal_supervised_training_pipeline_smoke_after_independent_approval"
            ],
            "public_redistribution": False,
            "synthetic_disclosure_required": True,
        },
        "training_authorized": False,
        "factual_truth_label": None,
    }


def dataset() -> tuple[bytes, list[dict[str, object]]]:
    rows = [row(f"sample_{index:02d}", f"text-{index}", []) for index in range(60)]
    rows[0]["proposed_labels"] = ["medical", "endorsement"]
    payload = "".join(
        json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in rows
    ).encode()
    return payload, rows


def selected(rows: list[dict[str, object]]) -> tuple[tuple[str, str], ...]:
    return tuple(
        (str(item["sample_id"]), str(item["text_sha256"])) for item in rows[:2]
    )


def activation() -> dict[str, object]:
    return {
        "schema_version": "claim_type_two_sample_execution_activation_v1",
        "task_id": "B-TRAIN-60",
        "status": "APPROVED_RESTRICTED_EXECUTION",
        "purpose": "supervised_claim_type_training_smoke",
        "backend_product_sha": "1" * 40,
        "proposal_sha256": backend.PROPOSAL_SHA256,
        "proposal_review_sha": backend.A_PROPOSAL_REVIEW_SHA,
        "backend_review_sha": "2" * 40,
        "execution_activation_review_sha": "3" * 40,
        "data": {
            "dataset_role": "development_pipeline_smoke",
            "sha256": backend.DATASET_SHA256,
            "review_sha": backend.DATA_REVIEW_SHA,
        },
        "model": {
            "name": "hfl/chinese-macbert-base",
            "revision": backend.MODEL_REVISION,
            "lock_sha256": backend.MODEL_LOCK_SHA256,
            "license_review_sha": backend.MODEL_LICENSE_REVIEW_SHA,
        },
        "selected_samples": [
            {"sample_id": sample_id, "text_sha256": digest}
            for sample_id, digest in backend.SELECTORS
        ],
        "runtime": dict(backend.RUNTIME),
        "execution_authorized": True,
    }


def write_json(path: Path, value: object) -> str:
    payload = (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode()
    path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


def exact_examples() -> tuple[backend.ClaimTypeExample, ...]:
    return (
        backend.ClaimTypeExample(
            backend.SELECTORS[0][0],
            "positive",
            backend.SELECTORS[0][1],
            (0, 0, 0, 1, 1),
        ),
        backend.ClaimTypeExample(
            backend.SELECTORS[1][0],
            "zero",
            backend.SELECTORS[1][1],
            (0, 0, 0, 0, 0),
        ),
    )


def exact_owned_model() -> backend.OwnedModelBytes:
    return backend.OwnedModelBytes(
        files={
            "config.json": b'{"model_type":"bert"}\n',
            "pytorch_model.bin": b"approved-weights",
            "special_tokens_map.json": b'{"pad_token":"[PAD]"}\n',
            "tokenizer.json": b"approved-tokenizer",
        },
        lock_sha256=backend.MODEL_LOCK_SHA256,
    )


def test_exact_reviewed_bytes_produce_two_distinct_label_vectors(monkeypatch) -> None:
    payload, rows = dataset()
    monkeypatch.setattr(backend, "DATASET_SHA256", hashlib.sha256(payload).hexdigest())
    examples = select_reviewed_examples(
        payload,
        selected(rows),
        expected_sha256=hashlib.sha256(payload).hexdigest(),
    )
    assert examples[0].labels == tuple(
        float(label in {"medical", "endorsement"}) for label in LABELS
    )
    assert examples[1].labels == (0.0,) * len(LABELS)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda rows: rows[0].update(training_authorized=True), "DATA_SCOPE_INVALID"),
        (lambda rows: rows[0].update(review_status="approved"), "DATA_SCOPE_INVALID"),
        (lambda rows: rows[0].update(extra=True), "DATA_FIELDS_MISMATCH"),
        (
            lambda rows: rows[0].update(proposed_labels=["truth_label"]),
            "DATA_LABELS_INVALID",
        ),
        (lambda rows: rows[0].update(text="changed"), "DATA_ROW_IDENTITY_INVALID"),
    ],
)
def test_dataset_scope_and_schema_mutations_fail_closed(
    mutation: object, message: str, monkeypatch
) -> None:
    _, original = dataset()
    rows = deepcopy(original)
    mutation(rows)
    payload = "".join(
        json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in rows
    ).encode()
    monkeypatch.setattr(backend, "DATASET_SHA256", hashlib.sha256(payload).hexdigest())
    with pytest.raises(MacBertBackendError, match=message):
        select_reviewed_examples(
            payload,
            selected(rows),
            expected_sha256=hashlib.sha256(payload).hexdigest(),
        )


def test_consumed_production_activation_is_revoked_before_any_access(
    tmp_path, monkeypatch
) -> None:
    touched = []
    monkeypatch.setattr(
        backend,
        "_read_frozen_json",
        lambda *_args: touched.append("proposal_or_activation"),
    )
    monkeypatch.setattr(
        backend,
        "load_frozen_examples",
        lambda *_args: touched.append("data"),
    )
    monkeypatch.setattr(
        backend,
        "_load_owned_model_bytes",
        lambda *_args: touched.append("model"),
    )
    monkeypatch.setattr(
        backend,
        "_load_runtime_dependencies",
        lambda: touched.append("dependencies"),
    )

    with pytest.raises(MacBertBackendError, match="EXECUTION_ACTIVATION_NOT_FROZEN"):
        execute_activated_two_sample_smoke(
            PROPOSAL,
            ACTIVATION,
            tmp_path / "data",
            tmp_path / "model",
            tmp_path / "lock",
        )

    assert touched == []


def test_frozen_activation_byte_drift_rejects_before_data_or_model_access(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(
        backend,
        "FROZEN_ACTIVATION_SHA256",
        hashlib.sha256(ACTIVATION.read_bytes()).hexdigest(),
    )
    changed_activation = tmp_path / "activation.json"
    changed_activation.write_bytes(ACTIVATION.read_bytes() + b"\n")
    touched = []
    monkeypatch.setattr(
        backend,
        "load_frozen_examples",
        lambda *_args: touched.append("data"),
    )
    with pytest.raises(MacBertBackendError, match="ACTIVATION_SHA256_MISMATCH"):
        execute_activated_two_sample_smoke(
            PROPOSAL,
            changed_activation,
            tmp_path / "data",
            tmp_path / "model",
            tmp_path / "lock",
        )
    assert touched == []


def test_unique_entrypoint_has_no_samples_or_runtime_overrides() -> None:
    parameters = inspect.signature(execute_activated_two_sample_smoke).parameters
    assert "examples" not in parameters
    assert "seed" not in parameters
    assert "device" not in parameters
    assert "max_length" not in parameters
    assert "learning_rate" not in parameters


def test_exact_activation_dispatches_only_exact_selected_examples(
    tmp_path, monkeypatch
) -> None:
    runtime = RuntimeFixture()
    activation_path = tmp_path / "activation.json"
    digest = write_json(activation_path, activation())
    monkeypatch.setattr(backend, "FROZEN_ACTIVATION_SHA256", digest)
    examples = exact_examples()
    monkeypatch.setattr(
        backend, "load_frozen_examples", lambda path, selectors: examples
    )
    monkeypatch.setattr(
        backend, "_load_owned_model_bytes", lambda model, lock: exact_owned_model()
    )
    monkeypatch.setattr(
        backend,
        "_load_runtime_dependencies",
        lambda: runtime.dependencies,
    )
    result = execute_activated_two_sample_smoke(
        PROPOSAL,
        activation_path,
        tmp_path / "data",
        tmp_path,
        tmp_path / "lock",
    )
    assert result["sample_ids"] == [example.sample_id for example in examples]
    assert runtime.backward_calls == runtime.optimizer_steps == 1


def test_proposal_byte_drift_rejects_before_data_or_model_access(
    tmp_path, monkeypatch
) -> None:
    activation_path = tmp_path / "activation.json"
    digest = write_json(activation_path, activation())
    monkeypatch.setattr(backend, "FROZEN_ACTIVATION_SHA256", digest)
    changed_proposal = tmp_path / "proposal.json"
    changed_proposal.write_bytes(PROPOSAL.read_bytes() + b"\n")
    touched = []
    monkeypatch.setattr(
        backend,
        "load_frozen_examples",
        lambda *_args: touched.append("data"),
    )
    with pytest.raises(MacBertBackendError, match="PROPOSAL_SHA256_MISMATCH"):
        execute_activated_two_sample_smoke(
            changed_proposal,
            activation_path,
            tmp_path / "data",
            tmp_path / "model",
            tmp_path / "lock",
        )
    assert touched == []


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda value: value.update(extra=True), "ACTIVATION_FIELDS_MISMATCH"),
        (lambda value: value.pop("status"), "ACTIVATION_FIELDS_MISMATCH"),
        (
            lambda value: value.update(execution_authorized=False),
            "ACTIVATION_SCOPE_NOT_APPROVED",
        ),
        (
            lambda value: value.update(status="PENDING"),
            "ACTIVATION_SCOPE_NOT_APPROVED",
        ),
        (
            lambda value: value["runtime"].update(seed=1),
            "ACTIVATION_RUNTIME_MISMATCH",
        ),
        (
            lambda value: value["runtime"].update(max_length=64),
            "ACTIVATION_RUNTIME_MISMATCH",
        ),
        (
            lambda value: value["runtime"].update(learning_rate=0.1),
            "ACTIVATION_RUNTIME_MISMATCH",
        ),
        (
            lambda value: value["runtime"].update(device="cpu"),
            "ACTIVATION_RUNTIME_MISMATCH",
        ),
        (
            lambda value: value["runtime"].update(backend="other"),
            "ACTIVATION_RUNTIME_MISMATCH",
        ),
        (
            lambda value: value["runtime"].update(optimizer_steps=2),
            "ACTIVATION_RUNTIME_MISMATCH",
        ),
        (
            lambda value: value["runtime"].update(formal_metrics_enabled=True),
            "ACTIVATION_RUNTIME_MISMATCH",
        ),
        (
            lambda value: value["runtime"].update(checkpoint_publication_enabled=True),
            "ACTIVATION_RUNTIME_MISMATCH",
        ),
        (
            lambda value: value.update(
                selected_samples=list(reversed(value["selected_samples"]))
            ),
            "ACTIVATION_SAMPLE_SET_MISMATCH",
        ),
        (
            lambda value: value["data"].update(sha256="0" * 64),
            "ACTIVATION_DATA_MISMATCH",
        ),
        (
            lambda value: value["model"].update(revision="main"),
            "ACTIVATION_MODEL_MISMATCH",
        ),
        (
            lambda value: value.update(backend_review_sha=None),
            "ACTIVATION_BACKEND_REVIEW_SHA_INVALID",
        ),
        (
            lambda value: value.update(execution_activation_review_sha="pending"),
            "ACTIVATION_EXECUTION_ACTIVATION_REVIEW_SHA_INVALID",
        ),
        (
            lambda value: value.update(backend_product_sha=True),
            "ACTIVATION_BACKEND_PRODUCT_SHA_INVALID",
        ),
    ],
)
def test_activation_mutations_reject_before_data_or_model_access(
    tmp_path, monkeypatch, mutation, message
) -> None:
    value = activation()
    mutation(value)
    activation_path = tmp_path / "activation.json"
    digest = write_json(activation_path, value)
    monkeypatch.setattr(backend, "FROZEN_ACTIVATION_SHA256", digest)
    touched = []
    monkeypatch.setattr(
        backend,
        "load_frozen_examples",
        lambda *_args: touched.append("data"),
    )
    with pytest.raises(MacBertBackendError, match=message):
        execute_activated_two_sample_smoke(
            PROPOSAL,
            activation_path,
            tmp_path / "data",
            tmp_path / "model",
            tmp_path / "lock",
        )
    assert touched == []


class RuntimeFixture:
    def __init__(self, mutation_callback=None):
        self.mutation_callback = mutation_callback or (lambda _stage: None)
        self.backward_calls = 0
        self.forward_calls = 0
        self.optimizer_steps = 0
        self.tokenizer_payloads = []
        self.weight_payloads = []
        fixture = self

        class Value:
            def __init__(self, value=1.25):
                self.value = value

            def to(self, _device):
                return self

            def item(self):
                return self.value

            def backward(self):
                fixture.backward_calls += 1

            def detach(self):
                return self

            def cpu(self):
                return self

        class Cuda:
            @staticmethod
            def is_available():
                return True

            @staticmethod
            def manual_seed_all(_seed):
                return None

            @staticmethod
            def synchronize():
                return None

        class Optimizer:
            def __init__(self, _parameters, lr):
                assert lr == backend.RUNTIME["learning_rate"]

            def zero_grad(self, *, set_to_none):
                assert set_to_none is True

            def step(self):
                fixture.optimizer_steps += 1

        class Torch:
            cuda = Cuda()
            float32 = "float32"
            optim = type("Optim", (), {"AdamW": Optimizer})

            @staticmethod
            def manual_seed(_seed):
                return None

            @staticmethod
            def tensor(_value, *, dtype, device):
                assert dtype == "float32" and device == "cuda"
                return Value()

            @staticmethod
            def isfinite(_value):
                return Value(True)

            @staticmethod
            def load(stream, *, map_location, weights_only):
                assert map_location == "cpu" and weights_only is True
                fixture.mutation_callback("model")
                payload = stream.read()
                fixture.weight_payloads.append(payload)
                return {"bert.weight": "approved", "cls.predictions.bias": "drop"}

        class TokenizerCore:
            @classmethod
            def from_str(cls, payload):
                fixture.mutation_callback("tokenizer")
                fixture.tokenizer_payloads.append(payload)
                return cls()

        class FastTokenizer:
            def __init__(self, *, tokenizer_object, **special_tokens):
                assert isinstance(tokenizer_object, TokenizerCore)
                assert special_tokens == {"pad_token": "[PAD]"}

            def __call__(self, _texts, **_kwargs):
                return {"input_ids": Value(), "attention_mask": Value()}

        class Config:
            pass

        class AutoConfig:
            @staticmethod
            def for_model(model_type, **payload):
                assert model_type == "bert" and payload == {}
                return Config()

        class Model:
            def load_state_dict(self, state_dict, *, strict):
                assert strict is False and state_dict["bert.weight"] == "approved"
                return type(
                    "Incompatible",
                    (),
                    {
                        "missing_keys": [
                            "bert.pooler.dense.bias",
                            "bert.pooler.dense.weight",
                            "classifier.bias",
                            "classifier.weight",
                        ],
                        "unexpected_keys": ["cls.predictions.bias"],
                    },
                )()

            def to(self, _device):
                return self

            def train(self):
                return None

            def parameters(self):
                return ()

            def __call__(self, **_batch):
                fixture.forward_calls += 1
                return type("Output", (), {"loss": Value()})()

        class ModelFactory:
            @staticmethod
            def from_config(_config):
                return Model()

        self.dependencies = (
            Torch(),
            TokenizerCore,
            FastTokenizer,
            AutoConfig,
            ModelFactory,
        )


def locked_model_fixture(tmp_path):
    model_root = tmp_path / "model"
    model_root.mkdir()
    files = {
        "config.json": b'{"model_type":"bert"}\n',
        "pytorch_model.bin": b"approved-weights",
        "special_tokens_map.json": b'{"pad_token":"[PAD]"}\n',
        "tokenizer.json": b"approved-tokenizer",
    }
    rows = []
    for relative, payload in files.items():
        (model_root / relative).write_bytes(payload)
        rows.append(
            {
                "path": relative,
                "bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        )
    return model_root, files, {"files": rows, "source_evidence": []}


@pytest.mark.parametrize("target", ["tokenizer.json", "pytorch_model.bin"])
def test_transient_replacement_during_owned_byte_read_rejects_before_runtime(
    tmp_path, monkeypatch, target
) -> None:
    model_root, files, lock = locked_model_fixture(tmp_path)
    monkeypatch.setattr(backend, "load_lock", lambda *_args, **_kwargs: (lock, b"lock"))
    original_reader = backend._read_model_member

    def transient_reader(path):
        if path.name != target:
            return original_reader(path)
        approved = files[target]
        path.write_bytes(b"tampered")
        payload = path.read_bytes()
        path.write_bytes(approved)
        return payload

    monkeypatch.setattr(backend, "_read_model_member", transient_reader)
    with pytest.raises(MacBertBackendError, match="MODEL_MEMBER_BYTES_MISMATCH"):
        backend._load_owned_model_bytes(model_root, tmp_path / "lock")
    assert (model_root / target).read_bytes() == files[target]


def test_owned_model_bytes_require_exact_members_and_are_immutable(
    tmp_path, monkeypatch
) -> None:
    model_root, files, lock = locked_model_fixture(tmp_path)
    monkeypatch.setattr(backend, "load_lock", lambda *_args, **_kwargs: (lock, b"lock"))
    owned = backend._load_owned_model_bytes(model_root, tmp_path / "lock")
    assert dict(owned.files) == files
    with pytest.raises(TypeError):
        owned.files["tokenizer.json"] = b"tampered"

    (model_root / "extra.bin").write_bytes(b"extra")
    with pytest.raises(MacBertBackendError, match="MODEL_MEMBER_SET_MISMATCH"):
        backend._load_owned_model_bytes(model_root, tmp_path / "lock")


def test_tokenizer_and_model_consume_approved_bytes_despite_path_swap(
    tmp_path, monkeypatch
) -> None:
    model_root, files, lock = locked_model_fixture(tmp_path)

    def transient_swap(stage):
        target = "tokenizer.json" if stage == "tokenizer" else "pytorch_model.bin"
        path = model_root / target
        approved = files[target]
        path.write_bytes(b"tampered-and-restored")
        path.write_bytes(approved)

    runtime = RuntimeFixture(transient_swap)
    activation_path = tmp_path / "activation.json"
    digest = write_json(activation_path, activation())
    monkeypatch.setattr(backend, "FROZEN_ACTIVATION_SHA256", digest)
    monkeypatch.setattr(
        backend, "load_frozen_examples", lambda path, selectors: exact_examples()
    )
    monkeypatch.setattr(backend, "load_lock", lambda *_args, **_kwargs: (lock, b"lock"))
    monkeypatch.setattr(
        backend, "_load_runtime_dependencies", lambda: runtime.dependencies
    )
    result = execute_activated_two_sample_smoke(
        PROPOSAL,
        activation_path,
        tmp_path / "data",
        model_root,
        tmp_path / "lock",
    )
    assert runtime.tokenizer_payloads == ["approved-tokenizer"]
    assert runtime.weight_payloads == [b"approved-weights"]
    assert (
        runtime.forward_calls == runtime.backward_calls == runtime.optimizer_steps == 1
    )
    assert result["optimizer_steps"] == 1


def test_production_constants_remain_bound() -> None:
    assert DATASET_SHA256 == (
        "3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140"
    )
    assert backend.PROPOSAL_SHA256 == (
        "26be6b6e18fd8567665d0c46e6828c3100e93f8e983b6ab7592b2c9f9e85b4d4"
    )
    assert backend.FROZEN_ACTIVATION_SHA256 is None
