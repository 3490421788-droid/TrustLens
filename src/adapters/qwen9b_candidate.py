"""Explicit, single-attempt epoch1 candidate; never selected by the 4B default."""

from __future__ import annotations

import gc
import io
import json
from importlib import import_module
from pathlib import Path
from typing import Any, Literal

from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, field_validator

from src.schemas.case import CaseImage
from src.schemas.evidence import Evidence

from .qwen9b_runtime import (
    LOCK,
    REVISION,
    SYSTEM_EPOCH1,
    bound_file,
    canonical,
    digest,
    processor_for,
    strict_json,
    validate_decoding_contract,
    verify_adapter_receipt,
    verify_model_files,
)
from .xmodal import (
    CrossModalReviewError,
    ReviewAttempt,
    ReviewResult,
    SimilarityResult,
    _failure_code,
    parse_generated_cross_modal_decision,
)

ROOT = Path(__file__).resolve().parents[2]
ACCEPTANCE = ROOT / "configs/evidence_lora/dev4-acceptance-20261013.json"
DECODING = ROOT / "configs/evidence_lora/epoch1-greedy512.json"
EPOCH1_PROMPT_SHA256 = (
    "b386a0b2fd852446db6dd0ecfc8910646684f5383c950424e367abbe8e3d96da"
)


def candidate_failure_code(error: Exception) -> str:
    code = str(error)
    if code in {
        "GENERATION_PREFIX_CHANGED",
        "CANDIDATE_INPUT_HASH_MISMATCH",
        "CANDIDATE_IMAGE_BUDGET_INVALID",
        "CANDIDATE_SINGLE_BF16_CUDA_REQUIRED",
        "SEQUENCE_TOO_LONG_NO_SILENT_TRUNCATION",
        "DECODING_CONTRACT_CHANGED",
        "DECODING_DEFAULTS_VERSION_CHANGED",
        "CANDIDATE_PROMPT_CHANGED",
    }:
        return code
    return _failure_code(error)


class CandidateManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["qwen9b_epoch1_product_candidate_v1"]
    runtime_root: Path
    prompt_version: Literal["epoch1-r2"]
    max_new_tokens: Literal[512]
    max_attempts: Literal[1]
    deployment_status: Literal["candidate_not_default"]

    @field_validator("max_new_tokens", "max_attempts", mode="before")
    @classmethod
    def integer_budget(cls, value: Any) -> int:
        if type(value) is not int:
            raise ValueError("CANDIDATE_INTEGER_BUDGET_REQUIRED")
        return value

    @classmethod
    def read(cls, path: Path) -> CandidateManifest:
        manifest = cls.model_validate(strict_json(path.read_text(encoding="utf-8")))
        if not manifest.runtime_root.is_absolute():
            raise ValueError("CANDIDATE_ABSOLUTE_RUNTIME_ROOT_REQUIRED")
        return manifest

    @property
    def model_root(self) -> Path:
        return self.runtime_root / "model"

    @property
    def adapter_root(self) -> Path:
        return self.runtime_root / "runs/approved83-dev4-epoch1-20261013-r1/adapter"

    @property
    def prepared_root(self) -> Path:
        return self.runtime_root / "prepared/approved83-dev4-schema-r2-20261013"

    def verify(self, *, weights: bool) -> dict[str, Any]:
        """Hash local frozen inputs; this method never constructs a model."""
        if digest(SYSTEM_EPOCH1.encode("utf-8")) != EPOCH1_PROMPT_SHA256:
            raise ValueError("CANDIDATE_PROMPT_CHANGED")
        acceptance = json.loads(ACCEPTANCE.read_text(encoding="utf-8"))
        for entry in acceptance["required_files"]:
            path = bound_file(self.runtime_root, entry["path"], entry["sha256"])
            if path.stat().st_size != entry["bytes"]:
                raise ValueError("CANDIDATE_INPUT_SIZE_CHANGED")
        if digest(DECODING.read_bytes()) != acceptance["decoding_contract_sha256"]:
            raise ValueError("CANDIDATE_DECODING_CHANGED")
        verify_model_files(self.model_root, weights=weights)
        adapter = verify_adapter_receipt(self.adapter_root, self.prepared_root)
        return {
            "candidate": True,
            "base_revision": REVISION,
            "prompt_version": self.prompt_version,
            "system_prompt_sha256": digest(SYSTEM_EPOCH1.encode("utf-8")),
            "model_lock_sha256": digest(LOCK.read_bytes()),
            "prepared_manifest_sha256": adapter["prepared_manifest_sha256"],
            "adapter_files": adapter["files"],
            "decoding_contract_sha256": digest(DECODING.read_bytes()),
            "model_weights_verified": weights,
            "max_new_tokens": 512,
            "max_attempts": 1,
            "input_contract": "epoch1-r2 image_id/image/post_content; no upstream evidence or SigLIP scores supplied to Qwen",
        }


def candidate_model_root(path: Path) -> Path:
    """Configuration-only resolution for the API before starting child processes."""
    return CandidateManifest.read(path).model_root


class Qwen9bCandidateReviewer:
    model_revision = REVISION
    model_name = "Qwen3.5-9B + epoch1 LoRA (candidate)"

    def __init__(self, manifest_path: Path) -> None:
        self.spec = CandidateManifest.read(manifest_path)
        self.audit_metadata = self.spec.verify(weights=False)
        self.audit_metadata["manifest_sha256"] = digest(manifest_path.read_bytes())
        self._model: Any = None
        self._processor: Any = None
        self._used = False

    def _load(self) -> None:
        import torch
        from transformers import Qwen3_5ForConditionalGeneration

        # PEFT 是真实推理依赖；CPU 合同检查不要求安装完整推理环境。
        peft = import_module("peft")

        if (
            not torch.cuda.is_available()
            or not torch.cuda.is_bf16_supported()
            or torch.cuda.device_count() != 1
        ):
            raise ValueError("CANDIDATE_SINGLE_BF16_CUDA_REQUIRED")
        self.audit_metadata.update(self.spec.verify(weights=True))
        self._processor = processor_for(self.spec.model_root)
        base = Qwen3_5ForConditionalGeneration.from_pretrained(
            self.spec.model_root,
            local_files_only=True,
            trust_remote_code=False,
            dtype=torch.bfloat16,
            attn_implementation="sdpa",
            device_map={"": "cuda:0"},
        )
        self._model = peft.PeftModel.from_pretrained(
            base, self.spec.adapter_root, is_trainable=False, local_files_only=True
        )
        self._model.requires_grad_(False)
        self._model.eval()

    def review(
        self,
        *,
        post_content: str,
        images: tuple[tuple[CaseImage, bytes], ...],
        similarities: SimilarityResult,
        upstream_evidence: tuple[Evidence, ...],
    ) -> ReviewResult:
        if self._used:
            raise ValueError("CANDIDATE_ATTEMPT_BUDGET_EXHAUSTED")
        self._used = True  # Failed attempts are consumed too; no automatic retry.
        raw: str | None = None
        tokens: tuple[int, ...] | None = None
        eos: tuple[int, ...] = ()
        ended: bool | None = None
        pil_images: list[Image.Image] = []
        attempted = False
        try:
            if not 1 <= len(images) <= 6:
                raise ValueError("CANDIDATE_IMAGE_BUDGET_INVALID")
            content: list[dict[str, Any]] = []
            for item, payload in images:
                if digest(payload) != item.sha256:
                    raise ValueError("CANDIDATE_INPUT_HASH_MISMATCH")
                with Image.open(io.BytesIO(payload)) as image:
                    image.load()
                    decoded = ImageOps.exif_transpose(image).convert("RGB")
                pil_images.append(decoded)
                content.extend(
                    [
                        {"type": "text", "text": "image_id=" + item.image_id},
                        {"type": "image", "image": decoded},
                    ]
                )
            content.append({"type": "text", "text": post_content})
            self.audit_metadata["ignored_upstream_evidence_ids"] = [
                e.evidence_id for e in upstream_evidence
            ]
            self._load()
            import torch

            processor = self._processor
            model = self._model
            prompt = processor.apply_chat_template(
                [
                    {"role": "system", "content": SYSTEM_EPOCH1},
                    {"role": "user", "content": content},
                ],
                tokenize=True,
                return_dict=True,
                return_tensors="pt",
                enable_thinking=False,
                add_generation_prompt=True,
            )
            if prompt["input_ids"].numel() > 4096 - 512:
                raise ValueError("SEQUENCE_TOO_LONG_NO_SILENT_TRUNCATION")
            eos_id = processor.tokenizer.eos_token_id
            if type(eos_id) is not int or eos_id < 0:
                raise ValueError("GENERATION_METADATA_INVALID")
            eos = (eos_id,)
            overrides = {
                "do_sample": False,
                "max_new_tokens": 512,
                "pad_token_id": processor.tokenizer.pad_token_id,
                "eos_token_id": eos_id,
                "use_cache": True,
            }
            inherited = model.generation_config.to_dict()
            resolved = validate_decoding_contract(
                inherited, overrides, json.loads(DECODING.read_text(encoding="utf-8"))
            )
            self.audit_metadata.update(
                {
                    "prompt_token_sha256": digest(
                        canonical(prompt["input_ids"][0].tolist())
                    ),
                    "generation_config": {
                        "inherited": inherited,
                        "explicit_overrides": overrides,
                        "resolved": resolved,
                    },
                }
            )
            device = next(model.parameters()).device
            batch = {
                key: value.to(
                    device=device,
                    dtype=model.dtype if value.is_floating_point() else value.dtype,
                )
                for key, value in prompt.items()
            }
            attempted = True
            with torch.inference_mode():
                output = model.generate(**batch, **overrides)
            length = batch["input_ids"].shape[1]
            tokens = tuple(output[0, length:].tolist())
            ended = bool(tokens) and tokens[-1] == eos_id
            raw = processor.tokenizer.decode(
                tokens[:-1] if ended else tokens, skip_special_tokens=False
            )
            if not torch.equal(output[:, :length], batch["input_ids"]):
                raise ValueError("GENERATION_PREFIX_CHANGED")
            decision = parse_generated_cross_modal_decision(
                raw,
                allowed_image_ids={i.image_id for i, _ in images},
                allowed_evidence_ids=set(),
                generated_token_ids=tokens,
                eos_token_ids=eos,
                max_new_tokens=512,
            )
            attempt = ReviewAttempt(1, raw, tokens, eos, ended, None)
            return ReviewResult(decision, raw, 1, False, None, (attempt,))
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            code = candidate_failure_code(error)
            history = (
                (ReviewAttempt(1, raw, tokens, eos, ended, code),) if attempted else ()
            )
            raise CrossModalReviewError(code, history) from error
        finally:
            for decoded_image in pil_images:
                decoded_image.close()

    def close(self) -> None:
        self._model = None
        self._processor = None
        gc.collect()
