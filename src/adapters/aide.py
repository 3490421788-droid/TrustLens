"""AIDE single-image AIGC detection Adapter and isolated backend."""

from __future__ import annotations

import json
import math
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from src.schemas.case import Case, CaseImage
from src.schemas.evidence import Evidence
from src.schemas.references import validate_evidence_context

from .base import (
    AdapterError,
    AdapterRunContext,
    sha256_bytes,
    sha256_file,
    validate_evidence_artifacts,
    write_artifact_set,
)
from .image_input_quality import assess_aigc_input_quality

AIDE_SOURCE_COMMIT = "6725b710d5c437ab2f59792908ce0377dfc907de"
AIDE_CHECKPOINT_SHA256 = (
    "ce3a9d66c124e4c24846a6e513d4c66a7e34a16c46bd46a8041f809c2a4a756e"
)
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)
CLIP_MEAN = (0.48145466, 0.4578275, 0.40821073)
CLIP_STD = (0.26862954, 0.26130258, 0.27577711)


def _canonical_json(payload: dict[str, object]) -> bytes:
    try:
        return (
            json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            + "\n"
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "could not encode AIDE raw output JSON"
        ) from exc


def _validate_raw_output_json(payload: bytes, result: AideResult) -> None:
    try:
        parsed = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "AIDE raw output is not valid UTF-8 JSON"
        ) from exc
    expected_keys = {"schema_version", "class_order", "logits", "raw_softmax"}
    try:
        if not isinstance(parsed, dict) or set(parsed) != expected_keys:
            raise ValueError("raw object keys mismatch")
        if parsed["schema_version"] != "aide_raw_v2" or parsed["class_order"] != [
            "real",
            "fake",
        ]:
            raise ValueError("schema version or class order mismatch")
        logits, softmax = parsed["logits"], parsed["raw_softmax"]
        if (
            not isinstance(logits, list)
            or not isinstance(softmax, list)
            or len(logits) != 2
            or len(softmax) != 2
        ):
            raise ValueError("score arrays mismatch")
        values = (*logits, *softmax)
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            for value in values
        ):
            raise ValueError("raw scores must be numeric")
        numeric = tuple(float(value) for value in values)
        if not all(math.isfinite(value) for value in numeric):
            raise ValueError("raw scores must be finite")
        if numeric != (*result.logits, *result.raw_softmax):
            raise ValueError("raw scores disagree with backend result")
        if not all(0.0 <= value <= 1.0 for value in numeric[2:]) or not math.isclose(
            sum(numeric[2:]), 1.0, abs_tol=1e-5
        ):
            raise ValueError("raw softmax is invalid")
    except ValueError as exc:
        raise AdapterError(
            "MODEL_OUTPUT_INVALID", f"AIDE raw output mismatch: {exc}"
        ) from exc


@dataclass(frozen=True)
class AideResult:
    raw_output_json: bytes
    logits: tuple[float, float]
    raw_softmax: tuple[float, float]
    source_mode: str
    original_width: int
    original_height: int

    def __post_init__(self) -> None:
        if not self.raw_output_json:
            raise ValueError("raw_output_json must not be empty")
        if len(self.logits) != 2 or len(self.raw_softmax) != 2:
            raise ValueError("AIDE output must contain real and fake values")
        if not all(math.isfinite(value) for value in (*self.logits, *self.raw_softmax)):
            raise ValueError("AIDE scores must be finite")
        if not all(0.0 <= value <= 1.0 for value in self.raw_softmax):
            raise ValueError("raw_softmax values must be within [0, 1]")
        if not math.isclose(sum(self.raw_softmax), 1.0, abs_tol=1e-5):
            raise ValueError("raw_softmax values must sum to one")
        if not self.source_mode.strip():
            raise ValueError("source_mode must not be empty")
        if min(self.original_width, self.original_height) <= 0:
            raise ValueError("image dimensions must be positive")


class AideBackend(Protocol):
    model_revision: str

    def analyze_image(self, image_bytes: bytes) -> AideResult:
        """Analyze exact original bytes already verified by the Adapter."""

    def health_check(self) -> dict[str, object]:
        """Return locked source, checkpoint, and runtime facts."""


def _select_target(case: Case, target_image_id: str) -> CaseImage:
    matches = [image for image in case.post.images if image.image_id == target_image_id]
    if len(matches) != 1:
        raise AdapterError(
            "INPUT_VALIDATION_FAILED",
            f"AIDE target image does not exist exactly once: {target_image_id}",
        )
    return matches[0]


def _build_transform_chain(result: AideResult) -> list[dict[str, object]]:
    chain: list[dict[str, object]] = []
    if result.source_mode != "RGB":
        chain.append(
            {
                "operation": "color_convert",
                "source_mode": result.source_mode,
                "target_mode": "RGB",
            }
        )
    chain.extend(
        [
            {
                "operation": "custom",
                "name": "aide_dct_patch_selection",
                "parameters": {
                    "window_size": 32,
                    "stride": 16,
                    "frequency_grades": 6,
                    "selected_branches": [
                        "lowest_energy_1",
                        "highest_energy_1",
                        "lowest_energy_2",
                        "highest_energy_2",
                        "full_image",
                    ],
                    "reconstructed_patch_size": [32, 32],
                },
            },
            {
                "operation": "resize",
                "size": {"width": 256, "height": 256},
                "interpolation": "bilinear",
                "keep_aspect_ratio": False,
                "antialias": False,
            },
            {
                "operation": "custom",
                "name": "aide_five_branch_normalize",
                "parameters": {
                    "input_range": [0.0, 1.0],
                    "initial_imagenet": {
                        "mean": list(IMAGENET_MEAN),
                        "std": list(IMAGENET_STD),
                    },
                    "full_image_internal_clip": {
                        "mean": list(CLIP_MEAN),
                        "std": list(CLIP_STD),
                    },
                    "stack_shape": [1, 5, 3, 256, 256],
                },
            },
        ]
    )
    return chain


class AideAdapter:
    """Emit one Evidence 1.1 snapshot from the locked AIDE checkpoint."""

    def __init__(self, backend: AideBackend, target_image_id: str) -> None:
        if not target_image_id.strip():
            raise ValueError("target_image_id must not be empty")
        self._backend = backend
        self._target_image_id = target_image_id

    def analyze(self, case: Case, run_context: AdapterRunContext) -> list[Evidence]:
        if run_context.run.case_id != case.case_id:
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                f"run {run_context.run.run_id} does not belong to case {case.case_id}",
            )
        target = _select_target(case, self._target_image_id)
        image_bytes = run_context.resolve_input(target.path).read_bytes()
        if sha256_bytes(image_bytes) != target.sha256:
            raise AdapterError(
                "INPUT_HASH_MISMATCH",
                f"image {target.image_id} does not match CaseImage.sha256",
            )

        result = self._backend.analyze_image(image_bytes)
        input_quality = assess_aigc_input_quality(image_bytes)
        _validate_raw_output_json(result.raw_output_json, result)
        artifact_directory = run_context.artifact_directory(case.case_id)
        raw_relative = artifact_directory / "raw_output.json"
        fake_logit = result.logits[1]
        fake_ranking_score = result.raw_softmax[1]
        relation_status = "supports" if fake_ranking_score >= 0.5 else "insufficient"

        evidence = Evidence.model_validate(
            {
                "schema_version": "1.1",
                "evidence_id": run_context.evidence_id,
                "case_id": case.case_id,
                "run_id": run_context.run.run_id,
                "dimension": "image_forensics",
                "finding": (
                    f"AIDE fake 类原始 logit 为 {fake_logit:.6f}，"
                    f"未校准 softmax 排序分为 {fake_ranking_score:.6f}"
                ),
                "producer": {
                    "method": "aide_progan_classifier_v1",
                    "model_name": "AIDE",
                    "model_revision": self._backend.model_revision,
                    "role": "aigc_image_detection",
                    "preprocess_version": "aide_official_test_transform_v1",
                },
                "score": {
                    "raw_score": fake_logit,
                    "calibrated_score": None,
                    "risk_score": fake_ranking_score,
                    "evidence_strength": input_quality.evidence_strength,
                    "input_quality": input_quality.input_quality,
                    "threshold_version": "aide_raw_softmax_fake_0_5_uncalibrated_v1",
                },
                "provenance": {
                    "input_sha256": target.sha256,
                    "artifacts": [
                        {
                            "artifact_id": "art_raw_output",
                            "kind": "raw_output",
                            "path": raw_relative.as_posix(),
                            "sha256": sha256_bytes(result.raw_output_json),
                            "media_type": "application/json",
                        }
                    ],
                    "source_refs": [
                        {
                            "target_type": "image",
                            "target_id": target.image_id,
                            "sha256": target.sha256,
                        }
                    ],
                },
                "localization": {
                    "target_type": "image",
                    "target_id": target.image_id,
                    "coordinate_space": "aide_full_image_and_dct_patch_stack",
                    "mask_artifact_id": None,
                    "text_span": None,
                    "comment_ids": [],
                    "transform_chain": _build_transform_chain(result),
                },
                "relation": {
                    "status": relation_status,
                    "claim_ids": list(run_context.claim_ids),
                },
                "limitations": [
                    "raw softmax 仅作未校准内部排序，不是图片为 AIGC 的概率",
                    "当前加载 ProGAN 训练域 checkpoint，对未知生成器和美妆域需单独评测",
                    "AIDE 与 CO-SPY 属于相关证据，不得简单累计为独立高风险维度",
                ]
                + list(input_quality.limitations),
                "created_at": run_context.created_at,
            }
        )
        validate_evidence_context(case, run_context.run, [evidence])
        write_artifact_set(
            output_root=run_context.resolved_output_root,
            directory=artifact_directory,
            payloads={"raw_output.json": result.raw_output_json},
            overwrite=run_context.allow_artifact_overwrite,
            post_publish_validate=lambda: validate_evidence_artifacts(
                evidence, run_context.resolved_output_root
            ),
        )
        return [evidence]

    def health_check(self) -> dict[str, object]:
        return self._backend.health_check()


class AideSubprocessBackend:
    """Run AIDE inside its locked, incompatible model environment."""

    def __init__(
        self,
        *,
        python_executable: Path,
        worker_script: Path,
        source_root: Path,
        checkpoint: Path,
        timeout_seconds: float = 300.0,
    ) -> None:
        for name, path in {
            "python executable": python_executable,
            "worker script": worker_script,
            "checkpoint": checkpoint,
        }.items():
            if not path.resolve().is_file():
                raise AdapterError(
                    "MODEL_CONFIGURATION_INVALID", f"{name} does not exist: {path}"
                )
        if not source_root.resolve().is_dir():
            raise AdapterError(
                "MODEL_CONFIGURATION_INVALID", "AIDE source directory is missing"
            )
        checkpoint_hash = sha256_file(checkpoint)
        if checkpoint_hash != AIDE_CHECKPOINT_SHA256:
            raise AdapterError(
                "MODEL_HASH_MISMATCH", "AIDE checkpoint does not match locked SHA-256"
            )
        source_commit = self._git_output(source_root, "rev-parse", "HEAD")
        if source_commit != AIDE_SOURCE_COMMIT:
            raise AdapterError(
                "MODEL_SOURCE_MISMATCH", "AIDE source does not match locked commit"
            )
        dirty_entries = self._git_output(
            source_root, "status", "--porcelain"
        ).splitlines()
        unsafe_entries = [
            entry
            for entry in dirty_entries
            if "__pycache__/" not in entry.replace("\\", "/")
        ]
        if unsafe_entries:
            raise AdapterError(
                "MODEL_SOURCE_DIRTY", "AIDE source worktree is not clean"
            )
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

        self._python_executable = python_executable.resolve()
        self._worker_script = worker_script.resolve()
        self._source_root = source_root.resolve()
        self._checkpoint = checkpoint.resolve()
        self._source_commit = source_commit
        self._checkpoint_hash = checkpoint_hash
        self._timeout_seconds = timeout_seconds
        self._last_runtime: dict[str, object] | None = None
        self.model_revision = (
            f"source={source_commit}:checkpoint={checkpoint_hash}:"
            "openclip=convnext_xxlarge_architecture_only_pretrained_none"
        )

    @staticmethod
    def _git_output(source_root: Path, *arguments: str) -> str:
        try:
            completed = subprocess.run(
                ["git", "-C", str(source_root.resolve()), *arguments],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except (OSError, subprocess.CalledProcessError) as exc:
            raise AdapterError(
                "MODEL_CONFIGURATION_INVALID", "could not verify AIDE source repository"
            ) from exc
        return completed.stdout.strip()

    def analyze_image(self, image_bytes: bytes) -> AideResult:
        if not image_bytes:
            raise AdapterError("INPUT_VALIDATION_FAILED", "image bytes are empty")
        command = [
            str(self._python_executable),
            str(self._worker_script),
            "--source-root",
            str(self._source_root),
            "--checkpoint",
            str(self._checkpoint),
        ]
        started_at = time.perf_counter()
        try:
            completed = subprocess.run(
                command,
                input=image_bytes,
                check=True,
                capture_output=True,
                timeout=self._timeout_seconds,
                env={**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"},
            )
        except subprocess.TimeoutExpired as exc:
            raise AdapterError(
                "MODEL_TIMEOUT", "AIDE worker exceeded its timeout"
            ) from exc
        except (OSError, subprocess.CalledProcessError) as exc:
            stderr = getattr(exc, "stderr", b"") or b""
            message = stderr.decode("utf-8", errors="replace").strip()[-1000:]
            raise AdapterError(
                "MODEL_EXECUTION_FAILED",
                message or "AIDE worker failed without an error message",
            ) from exc

        total_latency_ms = (time.perf_counter() - started_at) * 1000.0
        try:
            payload = json.loads(completed.stdout.decode("utf-8"))
            raw_output = payload["raw_output"]
            runtime = payload["runtime"]
            if not isinstance(raw_output, dict) or not isinstance(runtime, dict):
                raise TypeError("worker objects are invalid")
            logits = raw_output["logits"]
            raw_softmax = raw_output["raw_softmax"]
            if not isinstance(logits, list) or not isinstance(raw_softmax, list):
                raise TypeError("score arrays are invalid")
            self._last_runtime = {
                **runtime,
                "subprocess_total_latency_ms": round(total_latency_ms, 4),
            }
            return AideResult(
                raw_output_json=_canonical_json(raw_output),
                logits=(float(logits[0]), float(logits[1])),
                raw_softmax=(float(raw_softmax[0]), float(raw_softmax[1])),
                source_mode=str(payload["source_mode"]),
                original_width=int(payload["original_width"]),
                original_height=int(payload["original_height"]),
            )
        except (
            IndexError,
            KeyError,
            TypeError,
            ValueError,
            json.JSONDecodeError,
        ) as exc:
            raise AdapterError(
                "MODEL_OUTPUT_INVALID", "AIDE worker returned invalid JSON"
            ) from exc

    def health_check(self) -> dict[str, object]:
        health: dict[str, object] = {
            "status": "ready",
            "python_executable": str(self._python_executable),
            "source_root": str(self._source_root),
            "source_commit": self._source_commit,
            "checkpoint_sha256": self._checkpoint_hash,
            "openclip_load_policy": "convnext_xxlarge architecture only; pretrained=None; strict checkpoint restore",
            "device": "cuda",
        }
        if self._last_runtime is not None:
            health["last_inference"] = self._last_runtime
        return health
