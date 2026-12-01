"""CO-SPY single-image AIGC detection Adapter and isolated backend."""

from __future__ import annotations

import json
import math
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

CO_SPY_SOURCE_COMMIT = "310d048387edaf11f236ed1c7180d0e1e823250f"
CO_SPY_ARTIFACT_SHA256 = (
    "76b4c13d37ee6a03d43986a3b9c76775e4cf5543c2b104bbde58ba7553929c26"
)
CO_SPY_SEMANTIC_SHA256 = (
    "d4076d7e0522bfb4c5921ea85b63ba22b2d4d96a3d6d0d676fc247d502a30b7a"
)
CO_SPY_FUSION_SHA256 = (
    "791ce1beecb95899c856056a55526f0e1054db8ddaebb3983af5ff43ea8cdb83"
)
CO_SPY_CLIP_SHA256 = "a2bf730a0c7debf160f7a6b50b3aaf3703e7e88ac73de7a314903141db026dcb"
CO_SPY_CLIP_FILES = {
    "config.json": (
        4519,
        "8a09b467700c58138c29d53c605b34ebc69beaadd13274a8a2af8ad2c2f4032a",
    ),
    "model.safetensors": (1710540580, CO_SPY_CLIP_SHA256),
    "preprocessor_config.json": (
        316,
        "910e70b3956ac9879ebc90b22fb3bc8a75b6a0677814500101a4c072bd7857bd",
    ),
}
CLIP_MEAN = (0.48145466, 0.45782750, 0.40821073)
CLIP_STD = (0.26862954, 0.26130258, 0.27577711)
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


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
            "ARTIFACT_WRITE_FAILED", "could not encode CO-SPY raw output JSON"
        ) from exc


def _validate_raw_output_json(payload: bytes, result: CoSpyResult) -> None:
    try:
        parsed = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "CO-SPY raw output is not valid UTF-8 JSON"
        ) from exc
    expected_keys = {"schema_version", "logit", "raw_sigmoid_score", "branch_logits"}
    try:
        if not isinstance(parsed, dict) or set(parsed) != expected_keys:
            raise ValueError("raw object keys mismatch")
        if parsed["schema_version"] != "co_spy_progan_raw_v1":
            raise ValueError("raw schema version mismatch")
        branches = parsed["branch_logits"]
        if not isinstance(branches, list) or len(branches) != 2:
            raise ValueError("branch logits mismatch")
        values = (parsed["logit"], parsed["raw_sigmoid_score"], *branches)
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            for value in values
        ):
            raise ValueError("raw scores must be numeric")
        numeric = tuple(float(value) for value in values)
        if not all(math.isfinite(value) for value in numeric):
            raise ValueError("raw scores must be finite")
        if numeric != (result.logit, result.raw_sigmoid_score, *result.branch_logits):
            raise ValueError("raw scores disagree with backend result")
        if not 0.0 <= numeric[1] <= 1.0:
            raise ValueError("raw sigmoid is out of range")
    except ValueError as exc:
        raise AdapterError(
            "MODEL_OUTPUT_INVALID", f"CO-SPY raw output mismatch: {exc}"
        ) from exc


@dataclass(frozen=True)
class CoSpyResult:
    raw_output_json: bytes
    logit: float
    raw_sigmoid_score: float
    branch_logits: tuple[float, float]
    source_mode: str
    original_width: int
    original_height: int
    resized_width: int
    resized_height: int
    crop_left: int
    crop_top: int
    crop_right: int
    crop_bottom: int

    def __post_init__(self) -> None:
        if not self.raw_output_json:
            raise ValueError("raw_output_json must not be empty")
        numeric_values = (self.logit, self.raw_sigmoid_score, *self.branch_logits)
        if not all(math.isfinite(value) for value in numeric_values):
            raise ValueError("CO-SPY scores must be finite")
        if not 0.0 <= self.raw_sigmoid_score <= 1.0:
            raise ValueError("raw_sigmoid_score must be within [0, 1]")
        if len(self.branch_logits) != 2:
            raise ValueError("branch_logits must contain semantic and artifact values")
        if not self.source_mode.strip():
            raise ValueError("source_mode must not be empty")
        if (
            min(
                self.original_width,
                self.original_height,
                self.resized_width,
                self.resized_height,
            )
            <= 0
        ):
            raise ValueError("image dimensions must be positive")
        if not (
            0 <= self.crop_left < self.crop_right <= self.resized_width
            and 0 <= self.crop_top < self.crop_bottom <= self.resized_height
        ):
            raise ValueError("crop box must fit within the resized image")


class CoSpyBackend(Protocol):
    model_revision: str

    def analyze_image(self, image_bytes: bytes) -> CoSpyResult:
        """Analyze exact original bytes already verified by the Adapter."""

    def health_check(self) -> dict[str, object]:
        """Return locked source, weight, and runtime facts."""


def _select_target(case: Case, target_image_id: str) -> CaseImage:
    matches = [image for image in case.post.images if image.image_id == target_image_id]
    if len(matches) != 1:
        raise AdapterError(
            "INPUT_VALIDATION_FAILED",
            f"CO-SPY target image does not exist exactly once: {target_image_id}",
        )
    return matches[0]


def _build_transform_chain(result: CoSpyResult) -> list[dict[str, object]]:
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
                "operation": "resize",
                "size": {
                    "width": result.resized_width,
                    "height": result.resized_height,
                },
                "interpolation": "bilinear",
                "keep_aspect_ratio": True,
                "antialias": True,
            },
            {
                "operation": "crop",
                "box": {
                    "left": result.crop_left,
                    "top": result.crop_top,
                    "right": result.crop_right,
                    "bottom": result.crop_bottom,
                },
            },
            {
                "operation": "custom",
                "name": "co_spy_parallel_branch_normalize",
                "parameters": {
                    "input_range": [0.0, 1.0],
                    "semantic": {
                        "mean": list(CLIP_MEAN),
                        "std": list(CLIP_STD),
                    },
                    "artifact": {
                        "mean": list(IMAGENET_MEAN),
                        "std": list(IMAGENET_STD),
                    },
                },
            },
        ]
    )
    return chain


class CoSpyAdapter:
    """Emit one Evidence 1.1 snapshot from the locked ProGAN fusion model."""

    def __init__(self, backend: CoSpyBackend, target_image_id: str) -> None:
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
        relation_status = (
            "supports" if result.raw_sigmoid_score >= 0.5 else "insufficient"
        )

        evidence = Evidence.model_validate(
            {
                "schema_version": "1.1",
                "evidence_id": run_context.evidence_id,
                "case_id": case.case_id,
                "run_id": run_context.run.run_id,
                "dimension": "image_forensics",
                "finding": (
                    "CO-SPY ProGAN 融合头原始 logit 为 "
                    f"{result.logit:.6f}，未校准 sigmoid 排序分为 "
                    f"{result.raw_sigmoid_score:.6f}"
                ),
                "producer": {
                    "method": "co_spy_progan_fusion_v1",
                    "model_name": "CO-SPY",
                    "model_revision": self._backend.model_revision,
                    "role": "aigc_image_detection",
                    "preprocess_version": "co_spy_progan_test_transform_v1",
                },
                "score": {
                    "raw_score": result.logit,
                    "calibrated_score": None,
                    "risk_score": result.raw_sigmoid_score,
                    "evidence_strength": input_quality.evidence_strength,
                    "input_quality": input_quality.input_quality,
                    "threshold_version": "co_spy_raw_sigmoid_0_5_uncalibrated_v1",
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
                    "coordinate_space": "co_spy_center_crop_224x224_px",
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
                    "raw sigmoid 仅作未校准内部排序，不是图片为 AIGC 的概率",
                    "当前只加载 CO-SPY ProGAN 训练域融合头，对未知生成器和美妆域需单独评测",
                    "CO-SPY 与其他 AIGC 分类器属于相关证据，不得简单累计为独立高风险维度",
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


class CoSpySubprocessBackend:
    """Run CO-SPY inside its locked, incompatible model environment."""

    def __init__(
        self,
        *,
        python_executable: Path,
        worker_script: Path,
        source_root: Path,
        semantic_weights: Path,
        artifact_weights: Path,
        fusion_weights: Path,
        clip_model_root: Path,
        timeout_seconds: float = 240.0,
    ) -> None:
        files = {
            "python executable": (python_executable, None),
            "worker script": (worker_script, None),
            "semantic weights": (semantic_weights, CO_SPY_SEMANTIC_SHA256),
            "artifact weights": (artifact_weights, CO_SPY_ARTIFACT_SHA256),
            "fusion weights": (fusion_weights, CO_SPY_FUSION_SHA256),
        }
        verified_hashes: dict[str, str] = {}
        for name, (path, expected_hash) in files.items():
            if not path.resolve().is_file():
                raise AdapterError(
                    "MODEL_CONFIGURATION_INVALID", f"{name} does not exist: {path}"
                )
            if expected_hash is not None:
                actual_hash = sha256_file(path)
                if actual_hash != expected_hash:
                    raise AdapterError(
                        "MODEL_HASH_MISMATCH", f"{name} does not match locked SHA-256"
                    )
                verified_hashes[name] = actual_hash
        if not source_root.resolve().is_dir() or not clip_model_root.resolve().is_dir():
            raise AdapterError(
                "MODEL_CONFIGURATION_INVALID", "CO-SPY source/CLIP directory is missing"
            )
        actual_clip_files = {
            path.relative_to(clip_model_root).as_posix()
            for path in clip_model_root.rglob("*")
            if path.is_file()
            and ".cache" not in path.relative_to(clip_model_root).parts
        }
        if actual_clip_files != set(CO_SPY_CLIP_FILES):
            raise AdapterError(
                "MODEL_FILE_SET_MISMATCH", "CO-SPY CLIP file set differs from lock"
            )
        for relative, (expected_size, expected_hash) in CO_SPY_CLIP_FILES.items():
            path = clip_model_root / relative
            if (
                path.stat().st_size != expected_size
                or sha256_file(path) != expected_hash
            ):
                raise AdapterError(
                    "MODEL_HASH_MISMATCH", f"CO-SPY CLIP file mismatch: {relative}"
                )
            verified_hashes[f"CLIP {relative}"] = expected_hash
        source_commit = self._git_output(source_root, "rev-parse", "HEAD")
        if source_commit != CO_SPY_SOURCE_COMMIT:
            raise AdapterError(
                "MODEL_SOURCE_MISMATCH", "CO-SPY source does not match locked commit"
            )
        if self._git_output(source_root, "status", "--porcelain"):
            raise AdapterError(
                "MODEL_SOURCE_DIRTY", "CO-SPY source worktree is not clean"
            )
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

        self._python_executable = python_executable.resolve()
        self._worker_script = worker_script.resolve()
        self._source_root = source_root.resolve()
        self._semantic_weights = semantic_weights.resolve()
        self._artifact_weights = artifact_weights.resolve()
        self._fusion_weights = fusion_weights.resolve()
        self._clip_model_root = clip_model_root.resolve()
        self._source_commit = source_commit
        self._verified_hashes = verified_hashes
        self._timeout_seconds = timeout_seconds
        self._last_runtime: dict[str, object] | None = None
        self.model_revision = (
            f"source={source_commit}:semantic={verified_hashes['semantic weights']}:"
            f"artifact={verified_hashes['artifact weights']}:"
            f"fusion={verified_hashes['fusion weights']}:"
            "clip="
            + ",".join(
                f"{name}:{verified_hashes[f'CLIP {name}']}"
                for name in sorted(CO_SPY_CLIP_FILES)
            )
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
                "MODEL_CONFIGURATION_INVALID",
                "could not verify CO-SPY source repository",
            ) from exc
        return completed.stdout.strip()

    def analyze_image(self, image_bytes: bytes) -> CoSpyResult:
        if not image_bytes:
            raise AdapterError("INPUT_VALIDATION_FAILED", "image bytes are empty")
        command = [
            str(self._python_executable),
            str(self._worker_script),
            "--source-root",
            str(self._source_root),
            "--semantic-weights",
            str(self._semantic_weights),
            "--artifact-weights",
            str(self._artifact_weights),
            "--fusion-weights",
            str(self._fusion_weights),
            "--clip-model-root",
            str(self._clip_model_root),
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
                "MODEL_TIMEOUT", "CO-SPY worker exceeded its timeout"
            ) from exc
        except (OSError, subprocess.CalledProcessError) as exc:
            stderr = getattr(exc, "stderr", b"") or b""
            message = stderr.decode("utf-8", errors="replace").strip()[-1000:]
            raise AdapterError(
                "MODEL_EXECUTION_FAILED",
                message or "CO-SPY worker failed without an error message",
            ) from exc

        total_latency_ms = (time.perf_counter() - started_at) * 1000.0
        try:
            payload = json.loads(completed.stdout.decode("utf-8"))
            raw_output = payload["raw_output"]
            runtime = payload["runtime"]
            if not isinstance(raw_output, dict) or not isinstance(runtime, dict):
                raise TypeError("worker objects are invalid")
            self._last_runtime = {
                **runtime,
                "subprocess_total_latency_ms": round(total_latency_ms, 4),
            }
            branches = raw_output["branch_logits"]
            if not isinstance(branches, list) or len(branches) != 2:
                raise TypeError("branch_logits must have two values")
            return CoSpyResult(
                raw_output_json=_canonical_json(raw_output),
                logit=float(raw_output["logit"]),
                raw_sigmoid_score=float(raw_output["raw_sigmoid_score"]),
                branch_logits=(float(branches[0]), float(branches[1])),
                source_mode=str(payload["source_mode"]),
                original_width=int(payload["original_width"]),
                original_height=int(payload["original_height"]),
                resized_width=int(payload["resized_width"]),
                resized_height=int(payload["resized_height"]),
                crop_left=int(payload["crop_left"]),
                crop_top=int(payload["crop_top"]),
                crop_right=int(payload["crop_right"]),
                crop_bottom=int(payload["crop_bottom"]),
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise AdapterError(
                "MODEL_OUTPUT_INVALID", "CO-SPY worker returned invalid JSON"
            ) from exc

    def health_check(self) -> dict[str, object]:
        health: dict[str, object] = {
            "status": "ready",
            "python_executable": str(self._python_executable),
            "source_root": str(self._source_root),
            "source_commit": self._source_commit,
            "clip_model_root": str(self._clip_model_root),
            "weight_sha256": self._verified_hashes,
            "device": "cuda",
        }
        if self._last_runtime is not None:
            health["last_inference"] = self._last_runtime
        return health
