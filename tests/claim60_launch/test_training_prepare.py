import copy
import json
import math

import pytest

from scripts.claim60_launch.__main__ import write_synthetic_output
from scripts.claim60_launch.prepare import (
    P3,
    FakeTrainingRuntime,
    PublicGit,
    run_synthetic,
)
from scripts.claim60_launch.train import (
    LABELS,
    StepOutput,
    TrainingFailure,
    digest,
    train_memory,
    verify_checkpoint,
)


@pytest.fixture(scope="module")
def claim60_review_history(require_archived_blob):
    require_archived_blob(P3, "scripts/claim_type_60_pair_adapter_contract_v2.py")


@pytest.fixture(scope="module")
def outcome(claim60_review_history):
    return run_synthetic()


def examples():
    result = []
    for i in range(1, 61):
        text = f"invented🙂{i}"
        labels = list(reversed(LABELS)) if i == 1 else [LABELS[i % 5]]
        result.append(
            {
                "ordinal": i,
                "sample_id": str(i),
                "text": text,
                "text_sha256": digest(text.encode()),
                "target": {"start": 0, "end": len(text)},
                "proposed_labels": labels,
                "label_vector": [int(x in labels) for x in LABELS],
            }
        )
    return tuple(result)


def test_complete_consumer_decoder_training_checkpoint(outcome, tmp_path):
    summary, checkpoint = outcome
    assert summary["optimizer_steps"] == 8 and summary["batch_sizes"] == [8] * 7 + [4]
    assert summary["ordinals"] == list(range(1, 61))
    assert summary["decoder_members"] == 10 and summary["runtime_events"] == 24
    assert summary["label_order"] == list(LABELS) and math.isfinite(
        summary["diagnostic_mean_loss"]
    )
    assert (
        summary["model_training_performed"]
        is summary["real_model_loaded"]
        is summary["formal_metrics"]
        is False
    )
    assert summary["checkpoint_roundtrip"] is True
    assert json.loads(checkpoint)["model_weights"] is False
    target = tmp_path / "new-run"
    write_synthetic_output(target, summary, checkpoint)
    assert (
        verify_checkpoint((target / "runtime.checkpoint.bin").read_bytes(), summary)
        == checkpoint
    )
    manifest = json.loads((target / "manifest.json").read_bytes())
    assert manifest["artifacts"]["runtime.checkpoint.bin"] == summary["checkpoint"]
    with pytest.raises(FileExistsError):
        write_synthetic_output(target, summary, checkpoint)


@pytest.mark.parametrize(
    "stage",
    ["synthetic_fake_forward", "synthetic_fake_backward", "synthetic_fake_step"],
)
def test_partial_failure_is_not_success(stage):
    runtime = FakeTrainingRuntime(fail_stage=stage)
    with pytest.raises(TrainingFailure) as failure:
        train_memory(examples(), runtime)
    assert failure.value.completed_steps == 0
    assert runtime.inner.steps == 0
    assert runtime.inner.events[-1] == stage
    assert failure.value.__cause__ is failure.value.cause


@pytest.mark.parametrize(
    "change", ["count", "text", "labels", "vector", "ordinal", "span"]
)
def test_data_invariants_before_runtime(change):
    rows = list(copy.deepcopy(examples()))
    if change == "count":
        rows.pop()
    if change == "text":
        rows[0]["text"] += "x"
    if change == "labels":
        rows[0]["proposed_labels"] = ["truth"]
    if change == "vector":
        rows[0]["label_vector"] = [0] * 5
    if change == "ordinal":
        rows[0]["ordinal"] = True
    if change == "span":
        rows[0]["target"]["end"] += 1
    runtime = FakeTrainingRuntime()
    with pytest.raises(ValueError):
        train_memory(tuple(rows), runtime)
    assert runtime.inner.events == []


@pytest.mark.parametrize("kind", ["nan", "shape", "checkpoint"])
def test_runtime_failure_does_not_export_success(kind):
    class Broken(FakeTrainingRuntime):
        def forward(self, rows):
            output = super().forward(rows)
            if kind == "nan":
                return StepOutput(output.logits, float("nan"))
            if kind == "shape":
                return StepOutput(((1.0,),) * len(rows), output.loss)
            return output

        def checkpoint(self):
            return b"" if kind == "checkpoint" else super().checkpoint()

    with pytest.raises(TrainingFailure) as failure:
        train_memory(examples(), Broken())
    assert failure.value.completed_steps == (8 if kind == "checkpoint" else 0)


def test_corrupt_checkpoint_fails(outcome):
    summary, checkpoint = outcome
    with pytest.raises(ValueError):
        verify_checkpoint(checkpoint + b"x", summary)
    with pytest.raises(ValueError):
        FakeTrainingRuntime.restore(b'{"format":"real"}')


def test_non_divisible_batch_and_epochs_are_complete():
    runtime = FakeTrainingRuntime()
    summary, checkpoint = train_memory(examples(), runtime, epochs=2, batch_size=7)
    assert summary["batch_sizes"] == ([7] * 8 + [4]) * 2
    assert summary["optimizer_steps"] == 18
    assert summary["ordinals"] == list(range(1, 61)) * 2
    assert FakeTrainingRuntime.restore(checkpoint).inner.steps == 18


def test_new_namespace_does_not_contaminate_local_c2(claim60_review_history):
    from scripts import claim_type_60_consumer_contract_v1 as local

    before = local.__file__
    run_synthetic(PublicGit())
    from scripts import claim_type_60_consumer_contract_v1 as after

    assert after is local and after.__file__ == before


def test_tensor_adapter_updates_parameters_and_restores_optimizer():
    from types import SimpleNamespace

    import torch

    from scripts.claim60_launch.torch_runtime import TorchRuntime

    class TinyModel(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.head = torch.nn.Linear(2, 5)

        def forward(self, input_ids):
            return self.head(input_ids.float())

    def tokenizer(texts, **kwargs):
        return {"input_ids": torch.tensor([[len(text), 1] for text in texts])}

    torch.manual_seed(42)
    bundle = SimpleNamespace(
        model=TinyModel(), tokenizer=tokenizer, hidden_size=2, labels=LABELS
    )
    before = bundle.model.head.weight.detach().clone()
    runtime = TorchRuntime(bundle, learning_rate=0.001)
    summary, checkpoint = train_memory(examples(), runtime)
    assert not torch.equal(before, bundle.model.head.weight)
    assert summary["optimizer_steps"] == 8 and runtime.completed_steps == 8
    assert all(
        torch.isfinite(parameter).all() for parameter in bundle.model.parameters()
    )
    restored = TorchRuntime(
        SimpleNamespace(
            model=TinyModel(), tokenizer=tokenizer, hidden_size=2, labels=LABELS
        ),
        learning_rate=0.001,
    )
    restored.restore(verify_checkpoint(checkpoint, summary))
    assert restored.completed_steps == 8
    assert torch.equal(restored.model.head.weight, bundle.model.head.weight)
    assert (
        restored.optimizer.state_dict()["state"].keys()
        == runtime.optimizer.state_dict()["state"].keys()
    )
    for key, value in runtime.optimizer.state_dict()["state"].items():
        for name, tensor in value.items():
            assert torch.equal(
                restored.optimizer.state_dict()["state"][key][name], tensor
            )


def test_data_adapter_consumes_all_proposed_labels_without_editing_source():
    from scripts.claim60_launch.data import SOURCE_IDENTITY, prepare_examples
    from scripts.claim60_launch.prepare import invented_rows
    from scripts.claim60_launch.train import encode

    raw = b"".join(encode(row) for row in invented_rows())
    identity = (len(raw), digest(raw))
    prepared = prepare_examples(raw, expected_identity=identity)
    assert len(prepared) == 60 and prepared[0]["label_vector"] == [1] * 5
    assert prepared[0]["proposed_labels"] == list(reversed(LABELS))
    assert json.loads(raw.splitlines()[0])["training_authorized"] is False
    assert identity != SOURCE_IDENTITY
    with pytest.raises(ValueError):
        prepare_examples(raw)
