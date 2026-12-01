"""Fixed decoder MLM and full NSP integrations; only tiny invented bytes."""

import io
import json

import pytest


@pytest.fixture(scope="module")
def claim60_decoder_history(require_archived_blob):
    from scripts.claim60_launch.local import DECODER_PRODUCT

    require_archived_blob(DECODER_PRODUCT, "scripts/claim60_model_decoder.py")


def test_fixed_decoder_sixty_row_training_checkpoint(claim60_decoder_history):
    _training_checkpoint("mlm")


def test_fixed_nsp_decoder_sixty_row_training_checkpoint(claim60_decoder_history):
    _training_checkpoint("nsp")


def _assert_state_equal(left, right):
    import torch

    if isinstance(left, torch.Tensor):
        assert isinstance(right, torch.Tensor) and torch.equal(left, right)
    elif isinstance(left, dict):
        assert left.keys() == right.keys()
        for key in left:
            _assert_state_equal(left[key], right[key])
    elif isinstance(left, (list, tuple)):
        assert type(left) is type(right) and len(left) == len(right)
        for a, b in zip(left, right, strict=True):
            _assert_state_equal(a, b)
    else:
        assert left == right


def test_fixed_nsp_cuda_sixty_row_training_checkpoint(claim60_decoder_history):
    import torch

    if not torch.cuda.is_available():
        pytest.skip("CUDA unavailable; this test must execute on the target GPU host")
    _training_checkpoint("nsp", device="cuda")


@pytest.mark.parametrize("mode", ["--plan", "--synthetic"])
def test_device_option_rejected_outside_real(mode):
    from scripts.claim60_launch.__main__ import main

    with pytest.raises(SystemExit) as failure:
        main([mode, "--device", "cpu"])
    assert failure.value.code == 2


def test_cuda_unavailable_does_not_fall_back(monkeypatch):
    from types import SimpleNamespace

    import torch

    from scripts.claim60_launch.torch_runtime import TorchRuntime
    from scripts.claim60_launch.train import LABELS

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    bundle = SimpleNamespace(hidden_size=8, labels=LABELS)
    with pytest.raises(ValueError, match="no CPU fallback"):
        TorchRuntime(bundle, device="cuda")


def _training_checkpoint(pretraining_head, *, device="cpu"):
    import torch
    from tokenizers import Tokenizer, models, normalizers, pre_tokenizers, processors
    from transformers import BertConfig, BertForMaskedLM, BertForPreTraining

    from scripts.claim60_launch.data import prepare_examples
    from scripts.claim60_launch.local import DECODER_PRODUCT, decode_bytes
    from scripts.claim60_launch.prepare import invented_rows
    from scripts.claim60_launch.torch_runtime import TorchRuntime
    from scripts.claim60_launch.train import (
        LABELS,
        digest,
        encode,
        train_memory,
        verify_checkpoint,
    )

    torch.set_num_threads(1)
    torch.manual_seed(9)
    config = BertConfig(
        vocab_size=8,
        hidden_size=8,
        num_hidden_layers=1,
        num_attention_heads=2,
        intermediate_size=16,
        max_position_embeddings=16,
        pad_token_id=0,
    )
    pretrained = (BertForMaskedLM if pretraining_head == "mlm" else BertForPreTraining)(
        config
    )
    state = pretrained.state_dict()
    state["bert.embeddings.position_ids"] = torch.arange(16).unsqueeze(0)
    weights = io.BytesIO()
    torch.save(state, weights)
    vocab = {
        token: index
        for index, token in enumerate(
            ["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]", "hello", "world", "cream"]
        )
    }
    tokenizer = Tokenizer(models.WordPiece(vocab, unk_token="[UNK]"))
    tokenizer.normalizer = normalizers.BertNormalizer()
    tokenizer.pre_tokenizer = pre_tokenizers.BertPreTokenizer()
    tokenizer.post_processor = processors.TemplateProcessing(
        single="[CLS] $A [SEP]",
        pair="[CLS] $A [SEP] $B:1 [SEP]:1",
        special_tokens=[("[CLS]", 2), ("[SEP]", 3)],
    )
    files = {
        "config.json": config.to_json_string().encode(),
        "pytorch_model.bin": weights.getvalue(),
        "tokenizer.json": tokenizer.to_str().encode(),
        "special_tokens_map.json": json.dumps(
            {
                "pad_token": "[PAD]",
                "unk_token": "[UNK]",
                "cls_token": "[CLS]",
                "sep_token": "[SEP]",
                "mask_token": "[MASK]",
            }
        ).encode(),
    }
    bundle = decode_bytes(files)
    assert DECODER_PRODUCT == "03ac4e6b462aa4ea2438825387d9b777fe57973c"
    nsp_keys = {"cls.seq_relationship.weight", "cls.seq_relationship.bias"}
    if pretraining_head == "nsp":
        assert nsp_keys.issubset(bundle.ignored_pretraining_keys)
        assert {"bert.pooler.dense.weight", "bert.pooler.dense.bias"}.issubset(
            bundle.ignored_pretraining_keys
        )
    else:
        assert nsp_keys.isdisjoint(bundle.ignored_pretraining_keys)
    assert bundle.model.encoder.pooler is None and tuple(bundle.labels) == LABELS
    raw = b"".join(encode(row) for row in invented_rows())
    examples = prepare_examples(raw, expected_identity=(len(raw), digest(raw)))
    before = bundle.model.classifier.weight.detach().clone()
    runtime = TorchRuntime(bundle, max_length=16, device=device)
    assert runtime.device == ("cuda:0" if device == "cuda" else "cpu")
    assert next(runtime.model.parameters()).device.type == (
        "cuda" if device == "cuda" else "cpu"
    )
    summary, checkpoint = train_memory(examples, runtime)
    assert summary["optimizer_steps"] == 8 and summary["batch_sizes"] == [8] * 7 + [4]
    assert summary["ordinals"] == list(range(1, 61))
    assert not torch.equal(before, bundle.model.classifier.weight.detach().cpu())
    rng_before_restore = torch.get_rng_state().clone()
    cuda_rng_before_restore = (
        torch.cuda.get_rng_state(0).clone() if device == "cuda" else None
    )
    restored = TorchRuntime(decode_bytes(files), max_length=16, device=device)
    if device == "cuda":
        torch.rand(3, device="cuda:0")
    torch.rand(3)
    restored.restore(verify_checkpoint(checkpoint, summary))
    assert restored.completed_steps == 8
    assert torch.equal(rng_before_restore, torch.get_rng_state())
    if device == "cuda":
        assert torch.equal(cuda_rng_before_restore, torch.cuda.get_rng_state(0))
    _assert_state_equal(runtime.optimizer.state_dict(), restored.optimizer.state_dict())
    for name, parameter in runtime.model.state_dict().items():
        assert torch.equal(parameter, restored.model.state_dict()[name])
    print(
        json.dumps(
            {
                "decoder": DECODER_PRODUCT,
                "pretraining_head": pretraining_head,
                "device": runtime.device,
                "cpu_cuda_rng_restore_verified": device == "cuda",
                "synthetic_rows": 60,
                "steps": 8,
                "checkpoint_bytes": len(checkpoint),
                "real_text_or_model_read": False,
            }
        )
    )


def test_cuda_peak_statistics_cold_process():
    import subprocess
    import sys

    import torch

    if not torch.cuda.is_available():
        pytest.skip("CUDA unavailable; cold-process check must execute on target host")
    code = """
import torch
from scripts.claim60_launch.local import initialize_device_statistics
assert torch.cuda.is_initialized() is False
initialize_device_statistics("cuda")
assert torch.cuda.is_initialized() is True
assert torch.cuda.max_memory_allocated(0) == 0
assert torch.cuda.max_memory_reserved(0) == 0
print("PASS_CUDA_COLD_PROCESS_INIT_STATS_NO_REAL_INPUTS")
"""
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, check=False
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
    assert b"PASS_CUDA_COLD_PROCESS_INIT_STATS_NO_REAL_INPUTS" in result.stdout
    print(result.stdout.decode("utf-8").strip())
