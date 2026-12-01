"""IML-ViT single-image localization Adapter and isolated subprocess backend."""

from __future__ import annotations

import base64
import io
import json
import math
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

from PIL import Image, UnidentifiedImageError

from src.schemas.case import Case, CaseImage
from src.schemas.evidence import Evidence
from src.schemas.references import validate_evidence_context

from .base import (
    AdapterError,
    AdapterRunContext,
    ArtifactSetClaim,
    claim_artifact_set,
    finalize_artifact_set_claim,
    rollback_artifact_set_claim,
    sha256_bytes,
    sha256_file,
    validate_evidence_artifacts,
    write_artifact_set,
)

IML_VIT_CHECKPOINT_SHA256 = (
    "9da3d79187fc21841e2b4aa235364187aacb6de6ead6dfd9be2f77ffc278d52d"
)
IML_VIT_SOURCE_COMMIT = "07dd2be0f4ea27a5c97c9fa5ffbe236733833eac"
IML_VIT_OUTPUT_SIZE = 1024
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def _canonical_json(payload: dict[str, object]) -> bytes:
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


@dataclass(frozen=True)
class IMLViTResult:
    """Model-native mask result plus deterministic raw output."""

    mask_png: bytes
    raw_output_json: bytes
    mask_min: float
    mask_max: float
    mask_mean: float
    fraction_above_threshold: float
    threshold: float
    source_mode: str
    original_width: int
    original_height: int
    output_width: int = IML_VIT_OUTPUT_SIZE
    output_height: int = IML_VIT_OUTPUT_SIZE

    def __post_init__(self) -> None:
        if not self.mask_png:
            raise ValueError("mask_png must not be empty")
        if not self.raw_output_json:
            raise ValueError("raw_output_json must not be empty")
        values = (
            self.mask_min,
            self.mask_max,
            self.mask_mean,
            self.fraction_above_threshold,
            self.threshold,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("mask summary values must be finite")
        if not 0.0 <= self.mask_min <= self.mask_max <= 1.0:
            raise ValueError("mask response range must be within [0, 1]")
        if not 0.0 <= self.mask_mean <= 1.0:
            raise ValueError("mask_mean must be within [0, 1]")
        if not 0.0 <= self.fraction_above_threshold <= 1.0:
            raise ValueError("fraction_above_threshold must be within [0, 1]")
        if not 0.0 < self.threshold < 1.0:
            raise ValueError("threshold must be within (0, 1)")
        if not self.source_mode.strip():
            raise ValueError("source_mode must not be empty")
        if (
            min(
                self.original_width,
                self.original_height,
                self.output_width,
                self.output_height,
            )
            <= 0
        ):
            raise ValueError("image dimensions must be positive")


class IMLViTBackend(Protocol):
    model_revision: str

    def analyze_image(self, image_bytes: bytes) -> IMLViTResult:
        """Analyze the exact original bytes already verified by the Adapter."""

    def health_check(self) -> dict[str, object]:
        """Return locked runtime, source, and checkpoint identity."""


def _select_target(case: Case, target_image_id: str) -> CaseImage:
    matches = [image for image in case.post.images if image.image_id == target_image_id]
    if len(matches) != 1:
        raise AdapterError(
            "INPUT_VALIDATION_FAILED",
            f"IML-ViT target image does not exist exactly once: {target_image_id}",
        )
    return matches[0]


def _build_transform_chain(
    result: IMLViTResult,
) -> list[dict[str, object]]:
    chain: list[dict[str, object]] = []
    if result.source_mode != "RGB":
        chain.append(
            {
                "operation": "color_convert",
                "source_mode": result.source_mode,
                "target_mode": "RGB",
            }
        )

    right = max(0, result.output_width - result.original_width)
    bottom = max(0, result.output_height - result.original_height)
    if right or bottom:
        chain.append(
            {
                "operation": "pad",
                "padding": {"top": 0, "right": right, "bottom": bottom, "left": 0},
                "mode": "constant",
                "fill": [0.0, 0.0, 0.0],
            }
        )

    chain.extend(
        [
            {
                "operation": "normalize",
                "mean": list(IMAGENET_MEAN),
                "std": list(IMAGENET_STD),
                "input_range": {"min": 0.0, "max": 255.0},
            },
            {
                "operation": "crop",
                "box": {
                    "left": 0,
                    "top": 0,
                    "right": result.output_width,
                    "bottom": result.output_height,
                },
            },
        ]
    )
    return chain


def _validate_mask_semantics(result: IMLViTResult) -> None:
    """Cross-check the published PNG, raw JSON, and Evidence-facing statistics."""

    expected_raw_keys = {
        "schema_version",
        "mask_shape",
        "mask_min",
        "mask_max",
        "mask_mean",
        "fraction_above_threshold",
        "threshold",
    }
    try:
        raw = json.loads(result.raw_output_json.decode("utf-8-sig"))
        if not isinstance(raw, dict) or set(raw) != expected_raw_keys:
            raise ValueError("raw output fields do not match the frozen schema")
        if raw["schema_version"] != "iml_vit_raw_v1":
            raise ValueError("raw output schema version is invalid")
        expected_shape = [1, 1, result.output_height, result.output_width]
        if raw["mask_shape"] != expected_shape:
            raise ValueError("raw mask shape does not match output dimensions")
        if (
            result.output_width != IML_VIT_OUTPUT_SIZE
            or result.output_height != IML_VIT_OUTPUT_SIZE
        ):
            raise ValueError("mask output must be 1024x1024")
        for key in (
            "mask_min",
            "mask_max",
            "mask_mean",
            "fraction_above_threshold",
            "threshold",
        ):
            raw_value = float(raw[key])
            result_value = float(getattr(result, key))
            if not math.isclose(raw_value, result_value, rel_tol=0.0, abs_tol=1e-12):
                raise ValueError(f"raw field contradicts result: {key}")

        with Image.open(io.BytesIO(result.mask_png)) as mask:
            mask.load()
            if mask.format != "PNG":
                raise ValueError("mask payload is not PNG")
            if mask.mode != "L":
                raise ValueError("mask PNG must be single-channel L mode")
            if mask.size != (result.output_width, result.output_height):
                raise ValueError("mask PNG dimensions contradict the result")
            pixels = mask.tobytes()
    except (
        KeyError,
        OSError,
        TypeError,
        UnicodeDecodeError,
        UnidentifiedImageError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        raise AdapterError(
            "MODEL_OUTPUT_INVALID", "IML-ViT mask and raw output are inconsistent"
        ) from exc

    pixel_count = len(pixels)
    if pixel_count != result.output_width * result.output_height:
        raise AdapterError(
            "MODEL_OUTPUT_INVALID", "IML-ViT mask pixel count is invalid"
        )
    mask_min = min(pixels) / 255.0
    mask_max = max(pixels) / 255.0
    mask_mean = sum(pixels) / (255.0 * pixel_count)
    fraction = sum(pixel / 255.0 >= result.threshold for pixel in pixels) / pixel_count
    quantization_tolerance = 0.5 / 255.0 + 1e-7
    fraction_tolerance = 1.0 / pixel_count + 1e-12
    checks = (
        (mask_min, result.mask_min, quantization_tolerance),
        (mask_max, result.mask_max, quantization_tolerance),
        (mask_mean, result.mask_mean, quantization_tolerance),
        (fraction, result.fraction_above_threshold, fraction_tolerance),
    )
    if any(
        not math.isclose(actual, reported, rel_tol=0.0, abs_tol=tolerance)
        for actual, reported, tolerance in checks
    ):
        raise AdapterError(
            "MODEL_OUTPUT_INVALID", "IML-ViT mask statistics contradict raw output"
        )


class IMLViTAdapter:
    """Validate one Case image and emit one Evidence 1.1 localization result."""

    def __init__(self, backend: IMLViTBackend, target_image_id: str) -> None:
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
        target_path = run_context.resolve_input(target.path)
        image_bytes = target_path.read_bytes()
        if sha256_bytes(image_bytes) != target.sha256:
            raise AdapterError(
                "INPUT_HASH_MISMATCH",
                f"image {target.image_id} does not match CaseImage.sha256",
            )
        artifact_directory = run_context.artifact_directory(case.case_id)
        claim = claim_artifact_set(
            output_root=run_context.resolved_output_root,
            directory=artifact_directory,
            overwrite=run_context.allow_artifact_overwrite,
            publication_claim=run_context.publication_claim,
        )
        try:
            evidence = self._analyze_claimed(
                case,
                run_context,
                target,
                image_bytes,
                artifact_directory,
                claim,
            )
        except Exception as error:
            if run_context.publication_claim is not None:
                raise
            try:
                rollback_artifact_set_claim(claim)
            except AdapterError as rollback_error:
                raise rollback_error from error
            raise
        if run_context.publication_claim is None:
            finalize_artifact_set_claim(claim)
        return [evidence]

    def _analyze_claimed(
        self,
        case: Case,
        run_context: AdapterRunContext,
        target: CaseImage,
        image_bytes: bytes,
        artifact_directory: PurePosixPath,
        claim: ArtifactSetClaim,
    ) -> Evidence:
        result = self._backend.analyze_image(image_bytes)
        _validate_mask_semantics(result)
        payloads = {
            "mask.png": result.mask_png,
            "raw_output.json": result.raw_output_json,
        }
        mask_relative = artifact_directory / "mask.png"
        raw_output_relative = artifact_directory / "raw_output.json"

        if result.mask_max >= result.threshold:
            relation_status = "supports"
            evidence_strength = "medium"
        else:
            relation_status = "insufficient"
            evidence_strength = "low"

        evidence = Evidence.model_validate(
            {
                "schema_version": "1.1",
                "evidence_id": run_context.evidence_id,
                "case_id": case.case_id,
                "run_id": run_context.run.run_id,
                "dimension": "image_forensics",
                "finding": (
                    "IML-ViT 局部篡改掩码最大响应为 "
                    f"{result.mask_max:.6f}，阈值以上区域占比为 "
                    f"{result.fraction_above_threshold:.6f}"
                ),
                "producer": {
                    "method": "iml_vit_localization_v1",
                    "model_name": "IML-ViT",
                    "model_revision": self._backend.model_revision,
                    "role": "image_manipulation_localization",
                    "preprocess_version": "iml_vit_upstream_pad_1024_v1",
                },
                "score": {
                    "raw_score": result.mask_max,
                    "calibrated_score": None,
                    "risk_score": result.fraction_above_threshold,
                    "evidence_strength": evidence_strength,
                    "input_quality": "acceptable",
                    "threshold_version": "iml_vit_area_above_response_0_5_uncalibrated_v1",
                },
                "provenance": {
                    "input_sha256": target.sha256,
                    "artifacts": [
                        {
                            "artifact_id": "art_mask",
                            "kind": "mask",
                            "path": mask_relative.as_posix(),
                            "sha256": sha256_bytes(payloads["mask.png"]),
                            "media_type": "image/png",
                        },
                        {
                            "artifact_id": "art_raw_output",
                            "kind": "raw_output",
                            "path": raw_output_relative.as_posix(),
                            "sha256": sha256_bytes(payloads["raw_output.json"]),
                            "media_type": "application/json",
                        },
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
                    "coordinate_space": (
                        f"iml_vit_model_{result.output_width}x{result.output_height}_px"
                    ),
                    "mask_artifact_id": "art_mask",
                    "text_span": None,
                    "comment_ids": [],
                    "transform_chain": _build_transform_chain(result),
                },
                "relation": {
                    "status": relation_status,
                    "claim_ids": list(run_context.claim_ids),
                },
                "limitations": [
                    "IML-ViT 掩码响应未经美妆领域校准，risk_score 仅表示模型空间中响应不低于 0.5 的面积占比",
                    "上游推理使用左上角 1024×1024 crop，超出区域不会进入本次模型输入",
                    "单模型响应不能单独证明图片被篡改，需结合其他图像与语义证据",
                ],
                "created_at": run_context.created_at,
            }
        )
        validate_evidence_context(case, run_context.run, [evidence])
        write_artifact_set(
            output_root=run_context.resolved_output_root,
            directory=artifact_directory,
            payloads=payloads,
            overwrite=False,
            post_publish_validate=lambda: validate_evidence_artifacts(
                evidence, run_context.resolved_output_root
            ),
            claim=claim,
        )
        return evidence

    def health_check(self) -> dict[str, object]:
        return self._backend.health_check()

    def model_info(self) -> dict[str, str]:
        return {
            "name": "IML-ViT",
            "revision": self._backend.model_revision,
            "profile": "local_fallback",
            "license": "MIT code; checkpoint redistribution not approved",
        }


class IMLViTSubprocessBackend:
    """Run the upstream model inside its locked Python 3.8 environment."""

    def __init__(
        self,
        *,
        python_executable: Path,
        worker_script: Path,
        source_root: Path,
        checkpoint: Path,
        expected_checkpoint_sha256: str = IML_VIT_CHECKPOINT_SHA256,
        expected_source_commit: str = IML_VIT_SOURCE_COMMIT,
        timeout_seconds: float = 180.0,
    ) -> None:
        for name, path in (
            ("python executable", python_executable),
            ("worker script", worker_script),
            ("checkpoint", checkpoint),
        ):
            if not path.resolve().is_file():
                raise AdapterError(
                    "MODEL_CONFIGURATION_INVALID", f"{name} does not exist: {path}"
                )
        if not source_root.resolve().is_dir():
            raise AdapterError(
                "MODEL_CONFIGURATION_INVALID",
                f"source root does not exist: {source_root}",
            )
        checkpoint_hash = sha256_file(checkpoint)
        if checkpoint_hash != expected_checkpoint_sha256:
            raise AdapterError(
                "MODEL_HASH_MISMATCH",
                "IML-ViT checkpoint does not match the locked SHA-256",
            )
        source_commit = self._git_output(source_root, "rev-parse", "HEAD")
        if source_commit != expected_source_commit:
            raise AdapterError(
                "MODEL_SOURCE_MISMATCH",
                "IML-ViT source does not match the locked commit",
            )
        if self._git_output(source_root, "status", "--porcelain"):
            raise AdapterError(
                "MODEL_SOURCE_DIRTY", "IML-ViT source worktree is not clean"
            )
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

        self._python_executable = python_executable.resolve()
        self._worker_script = worker_script.resolve()
        self._source_root = source_root.resolve()
        self._checkpoint = checkpoint.resolve()
        self._checkpoint_hash = checkpoint_hash
        self._source_commit = source_commit
        self._timeout_seconds = timeout_seconds
        self._last_runtime_metrics: dict[str, object] | None = None
        self.model_revision = f"source={source_commit}:checkpoint={checkpoint_hash}"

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
                "MODEL_CONFIGURATION_INVALID",
                "could not verify IML-ViT source repository",
            ) from exc
        return completed.stdout.strip()

    def analyze_image(self, image_bytes: bytes) -> IMLViTResult:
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
            )
        except subprocess.TimeoutExpired as exc:
            raise AdapterError(
                "MODEL_TIMEOUT", "IML-ViT worker exceeded its timeout"
            ) from exc
        except (OSError, subprocess.CalledProcessError) as exc:
            stderr = getattr(exc, "stderr", b"") or b""
            message = stderr.decode("utf-8", errors="replace").strip()[-1000:]
            raise AdapterError(
                "MODEL_EXECUTION_FAILED",
                message or "IML-ViT worker failed without an error message",
            ) from exc

        total_latency_ms = (time.perf_counter() - started_at) * 1000.0
        try:
            payload = json.loads(completed.stdout.decode("utf-8"))
            mask_png = base64.b64decode(payload.pop("mask_png_base64"), validate=True)
            raw_output = payload["raw_output"]
            if not isinstance(raw_output, dict):
                raise TypeError("raw_output must be an object")
            runtime = payload["runtime"]
            if not isinstance(runtime, dict):
                raise TypeError("runtime must be an object")
            self._last_runtime_metrics = {
                **runtime,
                "subprocess_total_latency_ms": round(total_latency_ms, 4),
            }
            return IMLViTResult(
                mask_png=mask_png,
                raw_output_json=_canonical_json(raw_output),
                mask_min=float(raw_output["mask_min"]),
                mask_max=float(raw_output["mask_max"]),
                mask_mean=float(raw_output["mask_mean"]),
                fraction_above_threshold=float(raw_output["fraction_above_threshold"]),
                threshold=float(raw_output["threshold"]),
                source_mode=str(payload["source_mode"]),
                original_width=int(payload["original_width"]),
                original_height=int(payload["original_height"]),
                output_width=int(payload["output_width"]),
                output_height=int(payload["output_height"]),
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise AdapterError(
                "MODEL_OUTPUT_INVALID", "IML-ViT worker returned invalid JSON"
            ) from exc

    def health_check(self) -> dict[str, object]:
        health: dict[str, object] = {
            "status": "ready",
            "python_executable": str(self._python_executable),
            "source_root": str(self._source_root),
            "source_commit": self._source_commit,
            "checkpoint": str(self._checkpoint),
            "checkpoint_sha256": self._checkpoint_hash,
            "device": "cuda",
        }
        if self._last_runtime_metrics is not None:
            health["last_inference"] = self._last_runtime_metrics
        return health
