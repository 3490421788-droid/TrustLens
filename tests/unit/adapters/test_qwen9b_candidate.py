"""Candidate contract probes use scripted CPU tensors, never model weights."""

import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import torch
from PIL import Image

from src.adapters import qwen9b_candidate as candidate
from src.adapters.xmodal import CrossModalReviewError, SimilarityResult
from src.schemas.case import CaseImage


def test_runtime_loader_attaches_frozen_lora_with_optional_peft(tmp_path, monkeypatch):
    calls = {}
    model = SimpleNamespace(
        requires_grad_=lambda value: calls.update(trainable=value),
        eval=lambda: calls.update(evaluation=True),
    )
    base = object()

    def load_base(path, **kwargs):
        calls["base"] = (path, kwargs)
        return base

    def load_adapter(actual_base, path, **kwargs):
        calls["adapter"] = (actual_base, path, kwargs)
        return model

    monkeypatch.setitem(
        sys.modules,
        "transformers",
        SimpleNamespace(
            Qwen3_5ForConditionalGeneration=SimpleNamespace(from_pretrained=load_base),
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "peft",
        SimpleNamespace(
            PeftModel=SimpleNamespace(from_pretrained=load_adapter),
        ),
    )
    # 只替换设备检测返回值；两个加载器均为替身，不创建 GPU 张量或读取权重。
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "is_bf16_supported", lambda: True)
    monkeypatch.setattr(torch.cuda, "device_count", lambda: 1)
    monkeypatch.setattr(candidate, "processor_for", lambda path: "processor")
    reviewer = object.__new__(candidate.Qwen9bCandidateReviewer)
    reviewer.spec = SimpleNamespace(
        model_root=tmp_path / "model",
        adapter_root=tmp_path / "adapter",
        verify=lambda **kwargs: {"model_weights_verified": kwargs["weights"]},
    )
    reviewer.audit_metadata = {}
    reviewer._load()
    assert calls["base"][0] == tmp_path / "model"
    assert calls["base"][1]["local_files_only"] is True
    assert calls["adapter"] == (
        base,
        tmp_path / "adapter",
        {
            "is_trainable": False,
            "local_files_only": True,
        },
    )
    assert calls["trainable"] is False and calls["evaluation"] is True
    assert reviewer.audit_metadata["model_weights_verified"] is True


def manifest_file(tmp_path: Path, **changes) -> Path:
    payload = {
        "schema_version": "qwen9b_epoch1_product_candidate_v1",
        "runtime_root": str(tmp_path),
        "prompt_version": "epoch1-r2",
        "max_new_tokens": 512,
        "max_attempts": 1,
        "deployment_status": "candidate_not_default",
    }
    payload.update(changes)
    path = tmp_path / "candidate.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "changes",
    [
        {"prompt_version": "bounded-r3"},
        {"max_new_tokens": 513},
        {"max_attempts": 2},
        {"runtime_root": "relative"},
        {"adapter": "smoke"},
        {"deployment_status": "production"},
    ],
)
def test_manifest_rejects_unapproved_candidate_changes(tmp_path, changes):
    with pytest.raises(ValueError):
        candidate.CandidateManifest.read(manifest_file(tmp_path, **changes))


def test_manifest_rejects_duplicate_keys(tmp_path):
    path = manifest_file(tmp_path)
    path.write_text(
        path.read_text().replace(
            '"max_attempts": 1', '"max_attempts": 1, "max_attempts": 1'
        )
    )
    with pytest.raises(ValueError, match="DUPLICATE_JSON_KEY"):
        candidate.CandidateManifest.read(path)


def test_candidate_prompt_drift_rejected_before_bound_input_reads(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(candidate, "SYSTEM_EPOCH1", candidate.SYSTEM_EPOCH1 + "changed")
    with pytest.raises(ValueError, match="CANDIDATE_PROMPT_CHANGED"):
        candidate.Qwen9bCandidateReviewer(manifest_file(tmp_path))


def test_candidate_constructor_rejects_changed_bound_file_before_model_load(
    tmp_path, monkeypatch
):
    spec_path = manifest_file(tmp_path)
    artifact = tmp_path / "adapter.bin"
    artifact.write_bytes(b"original fixture bytes")
    lock = tmp_path / "identity.json"
    lock.write_text(
        json.dumps(
            {
                "required_files": [
                    {
                        "path": "adapter.bin",
                        "bytes": artifact.stat().st_size,
                        "sha256": candidate.digest(artifact.read_bytes()),
                    }
                ]
            }
        )
    )
    monkeypatch.setattr(candidate, "ACCEPTANCE", lock)
    artifact.write_bytes(b"tampered fixture bytes")
    with pytest.raises(ValueError):
        candidate.Qwen9bCandidateReviewer(spec_path)


def scripted(
    tmp_path, monkeypatch, *, raw=None, tokens=None, wrong_prefix=False, fail=None
):
    raw = (
        raw
        if raw is not None
        else json.dumps(
            {
                "status": "unknown",
                "summary": "Scripted candidate",
                "findings": [
                    {
                        "status": "unknown",
                        "summary": "No visual claim",
                        "image_ids": ["img_after"],
                        "evidence_ids": [],
                    }
                ],
                "limitations": ["CPU scripted output only"],
            }
        )
    )
    tokens = tokens if tokens is not None else [101, 248046]
    contract = json.loads(candidate.DECODING.read_text(encoding="utf-8"))
    monkeypatch.setattr(
        candidate.CandidateManifest,
        "verify",
        lambda self, weights: {"model_weights_verified": False},
    )
    reviewer = candidate.Qwen9bCandidateReviewer(manifest_file(tmp_path))
    captured = {}

    class Tokenizer:
        eos_token_id = 248046
        pad_token_id = 248044

        def decode(self, ids, *, skip_special_tokens):
            captured["decoded_ids"] = list(ids)
            assert skip_special_tokens is False
            return raw

    class Processor:
        tokenizer = Tokenizer()

        def apply_chat_template(self, messages, **kwargs):
            captured["system"] = messages[0]["content"]
            captured["content_types"] = [p["type"] for p in messages[1]["content"]]
            captured["text"] = [
                p["text"] for p in messages[1]["content"] if p["type"] == "text"
            ]
            captured["template_options"] = kwargs
            return {"input_ids": torch.tensor([[11, 12, 13]])}

    class Model:
        generation_config = SimpleNamespace(to_dict=lambda: contract["inherited"])
        dtype = torch.float32
        calls = 0

        def parameters(self):
            return iter([torch.tensor([0.0])])

        def generate(self, **kwargs):
            self.calls += 1
            captured["overrides"] = {
                k: v for k, v in kwargs.items() if k != "input_ids"
            }
            if fail is not None:
                raise fail
            return torch.tensor(
                [([99, 12, 13] if wrong_prefix else [11, 12, 13]) + tokens]
            )

    reviewer._processor = Processor()
    reviewer._model = Model()
    reviewer._load = lambda: None
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(buffer, format="PNG")
    payload = buffer.getvalue()
    image = CaseImage(
        image_id="img_after",
        path="after.png",
        role="after",
        sha256=candidate.digest(payload),
    )
    inputs = {
        "post_content": "Untrusted scripted statement",
        "images": ((image, payload),),
        "similarities": SimilarityResult((), ()),
        "upstream_evidence": (),
    }
    return reviewer, inputs, captured


def test_candidate_uses_old_prompt_explicit_eos_and_one_attempt(tmp_path, monkeypatch):
    reviewer, inputs, captured = scripted(tmp_path, monkeypatch)
    result = reviewer.review(**inputs)
    assert result.attempts == 1 and not result.fallback_used
    assert captured["system"] == candidate.SYSTEM_EPOCH1
    assert captured["content_types"] == ["text", "image", "text"]
    assert captured["text"] == ["image_id=img_after", inputs["post_content"]]
    assert captured["template_options"]["enable_thinking"] is False
    assert captured["overrides"] == {
        "do_sample": False,
        "max_new_tokens": 512,
        "pad_token_id": 248044,
        "eos_token_id": 248046,
        "use_cache": True,
    }
    assert captured["decoded_ids"] == [101]
    assert result.attempt_history[0].generated_token_ids == (101, 248046)
    with pytest.raises(ValueError, match="CANDIDATE_ATTEMPT_BUDGET_EXHAUSTED"):
        reviewer.review(**inputs)
    assert reviewer._model.calls == 1


@pytest.mark.parametrize(
    "kwargs,code",
    [
        ({"tokens": [101]}, "GENERATION_NOT_TERMINATED"),
        ({"tokens": [101, 248046, 102, 248046]}, "GENERATION_INVALID_TERMINATION"),
        ({"tokens": [101] * 512 + [248046]}, "GENERATION_BUDGET_EXCEEDED"),
        ({"raw": "not json"}, "QWEN_OUTPUT_NOT_JSON"),
        ({"wrong_prefix": True}, "GENERATION_PREFIX_CHANGED"),
        ({"fail": RuntimeError("CUDA out of memory")}, "MODEL_OUT_OF_MEMORY"),
    ],
)
def test_candidate_failure_preserves_attempt_without_retry(
    tmp_path, monkeypatch, kwargs, code
):
    reviewer, inputs, _ = scripted(tmp_path, monkeypatch, **kwargs)
    with pytest.raises(CrossModalReviewError) as error:
        reviewer.review(**inputs)
    assert error.value.code == code
    assert len(error.value.history) == 1
    if "fail" not in kwargs:
        assert error.value.history[0].raw_output is not None
        assert error.value.history[0].generated_token_ids is not None
    with pytest.raises(ValueError, match="CANDIDATE_ATTEMPT_BUDGET_EXHAUSTED"):
        reviewer.review(**inputs)
    assert reviewer._model.calls == 1


def test_candidate_rejects_input_bytes_before_load(tmp_path, monkeypatch):
    reviewer, inputs, _ = scripted(tmp_path, monkeypatch)

    def forbidden():
        pytest.fail("model load must not be reached")

    reviewer._load = forbidden
    inputs["images"] = ((inputs["images"][0][0], b"changed"),)
    with pytest.raises(CrossModalReviewError) as error:
        reviewer.review(**inputs)
    assert not error.value.history
