"""MediaPipe before/after face-alignment Adapter and production backend."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, Self, cast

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

MEDIAPIPE_FACE_LANDMARKER_SHA256 = (
    "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
)
EXIF_ORIENTATION_TAG = 274


class EncodedBuffer(Protocol):
    def tobytes(self) -> bytes:
        """Return encoded bytes."""


class PNGEncoder(Protocol):
    def imencode(self, extension: str, image: object) -> tuple[bool, EncodedBuffer]:
        """Encode an image using an OpenCV-compatible API."""


def _encode_raw_output(payload: dict[str, object]) -> bytes:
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
            "ARTIFACT_WRITE_FAILED", "could not encode raw output JSON"
        ) from exc


def _encode_png(encoder: PNGEncoder, image: object) -> bytes:
    try:
        encoded, buffer = encoder.imencode(".png", image)
    except Exception as exc:
        raise AdapterError("ARTIFACT_WRITE_FAILED", "could not encode PNG") from exc
    if not encoded:
        raise AdapterError("ARTIFACT_WRITE_FAILED", "could not encode PNG")
    try:
        payload = buffer.tobytes()
    except Exception as exc:
        raise AdapterError("ARTIFACT_WRITE_FAILED", "could not encode PNG") from exc
    if not payload:
        raise AdapterError("ARTIFACT_WRITE_FAILED", "could not encode PNG")
    return payload


def _validate_raw_output_json(payload: bytes) -> None:
    try:
        parsed = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "raw output is not valid UTF-8 JSON"
        ) from exc
    if not isinstance(parsed, dict):
        raise AdapterError("ARTIFACT_WRITE_FAILED", "raw output JSON must be an object")


def _validate_rgb_input(image_bytes: bytes, image_id: str) -> str:
    """接受无旋转 RGB 和完全不透明 RGBA；后者不改变 RGB 像素或坐标。"""
    import io

    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            source_mode = image.mode
            orientation = image.getexif().get(EXIF_ORIENTATION_TAG, 1)
            image.load()
            opaque_rgba = (
                source_mode == "RGBA"
                and image.getchannel("A").getextrema() == (255, 255)
            )
    except (OSError, RuntimeError, UnidentifiedImageError, ValueError) as exc:
        raise AdapterError(
            "INPUT_VALIDATION_FAILED", f"image {image_id} cannot be decoded"
        ) from exc
    if source_mode != "RGB" and not opaque_rgba:
        raise AdapterError(
            "INPUT_VALIDATION_FAILED",
            f"image {image_id} must use RGB or fully opaque RGBA mode, got {source_mode}",
        )
    if orientation not in {None, 1}:
        raise AdapterError(
            "INPUT_VALIDATION_FAILED",
            f"image {image_id} must not require EXIF orientation correction",
        )
    return source_mode


@dataclass(frozen=True)
class MediaPipePairResult:
    """Model-native pair result plus the traceable alignment artifact."""

    raw_geometry_score: float
    risk_score: float
    finding: str
    alignment_png: bytes
    raw_output_json: bytes
    alignment_matrix: tuple[float, ...]
    output_width: int
    output_height: int
    evidence_strength: str
    input_quality: str
    relation_status: str
    limitations: tuple[str, ...]

    def __post_init__(self) -> None:
        if not math.isfinite(self.raw_geometry_score):
            raise ValueError("raw_geometry_score must be finite")
        if not 0.0 <= self.risk_score <= 1.0:
            raise ValueError("risk_score must be between 0 and 1")
        if not self.alignment_png:
            raise ValueError("alignment_png must not be empty")
        if not self.raw_output_json:
            raise ValueError("raw_output_json must not be empty")
        if len(self.alignment_matrix) != 6 or not all(
            math.isfinite(value) for value in self.alignment_matrix
        ):
            raise ValueError("alignment_matrix must contain six finite values")
        if self.output_width <= 0 or self.output_height <= 0:
            raise ValueError("output dimensions must be positive")


class MediaPipePairBackend(Protocol):
    model_revision: str

    def analyze_pair(
        self, before_bytes: bytes, after_bytes: bytes
    ) -> MediaPipePairResult:
        """Analyze the exact original bytes already verified by the Adapter."""

    def health_check(self) -> dict[str, object]:
        """Return backend availability and locked model identity."""

    def close(self) -> None:
        """Release native model resources."""


def _select_pair(case: Case) -> tuple[CaseImage, CaseImage]:
    before = [image for image in case.post.images if image.role.casefold() == "before"]
    after = [image for image in case.post.images if image.role.casefold() == "after"]
    if len(before) != 1 or len(after) != 1:
        raise AdapterError(
            "INPUT_VALIDATION_FAILED",
            "MediaPipe requires exactly one before image and one after image",
        )
    if before[0].image_id == after[0].image_id:
        raise AdapterError(
            "INPUT_VALIDATION_FAILED", "before and after must be different images"
        )
    return before[0], after[0]


class MediaPipeFaceAdapter:
    """Validate a Case pair and emit one schema-valid Evidence object."""

    def __init__(self, backend: MediaPipePairBackend) -> None:
        self._backend = backend

    def analyze(self, case: Case, run_context: AdapterRunContext) -> list[Evidence]:
        if run_context.run.case_id != case.case_id:
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                f"run {run_context.run.run_id} does not belong to case {case.case_id}",
            )
        before, after = _select_pair(case)
        before_path = run_context.resolve_input(before.path)
        after_path = run_context.resolve_input(after.path)
        before_bytes = before_path.read_bytes()
        after_bytes = after_path.read_bytes()
        input_modes: dict[str, str] = {}
        for case_image, input_bytes in ((before, before_bytes), (after, after_bytes)):
            actual_hash = sha256_bytes(input_bytes)
            if actual_hash != case_image.sha256:
                raise AdapterError(
                    "INPUT_HASH_MISMATCH",
                    f"image {case_image.image_id} does not match CaseImage.sha256",
                )
            input_modes[case_image.image_id] = _validate_rgb_input(
                input_bytes, case_image.image_id
            )

        has_opaque_rgba = "RGBA" in input_modes.values()
        source_normalization = (
            [{"operation": "color_convert", "source_mode": "RGBA", "target_mode": "RGB"}]
            if input_modes[before.image_id] == "RGBA"
            else []
        )

        result = self._backend.analyze_pair(before_bytes, after_bytes)
        _validate_raw_output_json(result.raw_output_json)
        artifact_directory = run_context.artifact_directory(case.case_id)
        artifact_payloads = {
            "alignment.png": result.alignment_png,
            "raw_output.json": result.raw_output_json,
        }
        expected_artifact_hashes = {
            filename: sha256_bytes(payload)
            for filename, payload in artifact_payloads.items()
        }
        alignment_relative = artifact_directory / "alignment.png"
        raw_output_relative = artifact_directory / "raw_output.json"

        evidence = Evidence.model_validate(
            {
                "schema_version": "1.1",
                "evidence_id": run_context.evidence_id,
                "case_id": case.case_id,
                "run_id": run_context.run.run_id,
                "dimension": "image_forensics",
                "finding": result.finding,
                "producer": {
                    "method": "mediapipe_alignment_v1",
                    "model_name": "MediaPipe Face Landmarker",
                    "model_revision": self._backend.model_revision,
                    "role": "geometry_alignment_baseline",
                    "preprocess_version": (
                        "mediapipe_pair_opaque_rgba_pipeline_v4"
                        if has_opaque_rgba
                        else "mediapipe_pair_rgb_only_pipeline_v3"
                    ),
                },
                "score": {
                    "raw_score": float(result.raw_geometry_score),
                    "calibrated_score": None,
                    "risk_score": float(result.risk_score),
                    "evidence_strength": result.evidence_strength,
                    "input_quality": result.input_quality,
                    "threshold_version": "mediapipe_geometry_thresholds_v1",
                },
                "provenance": {
                    "input_sha256": after.sha256,
                    "artifacts": [
                        {
                            "artifact_id": "art_alignment",
                            "kind": "alignment",
                            "path": alignment_relative.as_posix(),
                            "sha256": expected_artifact_hashes["alignment.png"],
                            "media_type": "image/png",
                        },
                        {
                            "artifact_id": "art_raw_output",
                            "kind": "raw_output",
                            "path": raw_output_relative.as_posix(),
                            "sha256": expected_artifact_hashes["raw_output.json"],
                            "media_type": "application/json",
                        },
                    ],
                    "source_refs": [
                        {
                            "target_type": "image",
                            "target_id": before.image_id,
                            "sha256": before.sha256,
                        },
                        {
                            "target_type": "image",
                            "target_id": after.image_id,
                            "sha256": after.sha256,
                        },
                    ],
                },
                "localization": {
                    "target_type": "image",
                    "target_id": after.image_id,
                    "coordinate_space": "after_original_image_px",
                    "mask_artifact_id": None,
                    "text_span": None,
                    "comment_ids": [],
                    "transform_chain": [
                        *source_normalization,
                        {
                            "operation": "color_convert",
                            "source_mode": "RGB",
                            "target_mode": "BGR",
                        },
                        {
                            "operation": "align",
                            "method": "similarity",
                            "source_target_id": before.image_id,
                            "reference_target_id": after.image_id,
                            "matrix": list(result.alignment_matrix),
                            "output_size": {
                                "width": result.output_width,
                                "height": result.output_height,
                            },
                            "interpolation": "bilinear",
                            "border_mode": "reflect",
                            "border_fill": None,
                        },
                    ],
                },
                "relation": {
                    "status": result.relation_status,
                    "claim_ids": list(run_context.claim_ids),
                },
                "limitations": [
                    *(
                        [
                            (
                                "transform_chain 记录 before/source 到对齐输出的像素链；"
                                "after/reference 若为不透明 RGBA，仅移除全 255 的 alpha 通道，RGB 像素和坐标不变"
                            ),
                            "不透明 RGBA 兼容档仍拒绝灰度、有透明区域和需要 EXIF orientation 纠正的图片",
                        ]
                        if has_opaque_rgba
                        else [
                            "transform_chain 记录 before/source 到对齐输出的像素链；after/reference 在输入边界限定为无需 EXIF 纠正的 RGB 像素矩阵",
                            "RGB 输入使用既有 v3 处理；仍拒绝灰度、有透明区域和需要 EXIF orientation 纠正的图片",
                        ]
                    ),
                    *result.limitations,
                ],
                "created_at": run_context.created_at,
            }
        )
        validate_evidence_context(case, run_context.run, [evidence])
        write_artifact_set(
            output_root=run_context.resolved_output_root,
            directory=artifact_directory,
            payloads=artifact_payloads,
            overwrite=run_context.allow_artifact_overwrite,
        )
        validate_evidence_artifacts(evidence, run_context.resolved_output_root)
        return [evidence]

    def health_check(self) -> dict[str, object]:
        return self._backend.health_check()

    def model_info(self) -> dict[str, str]:
        return {
            "name": "MediaPipe Face Landmarker",
            "revision": self._backend.model_revision,
            "profile": "local_fallback",
            "license": "Apache-2.0 code; task weight redistribution not approved",
        }


class MediaPipeFaceBackend:
    """MediaPipe Tasks backend loaded once for repeated Adapter calls."""

    def __init__(
        self,
        task_model: Path,
        expected_sha256: str = MEDIAPIPE_FACE_LANDMARKER_SHA256,
    ) -> None:
        actual_hash = sha256_file(task_model)
        if actual_hash != expected_sha256:
            raise AdapterError(
                "MODEL_HASH_MISMATCH",
                "MediaPipe task model does not match the locked SHA-256",
            )

        import mediapipe as mp  # type: ignore[import-untyped]
        from mediapipe.tasks.python import BaseOptions  # type: ignore[import-untyped]
        from mediapipe.tasks.python.vision import (  # type: ignore[import-untyped]
            FaceLandmarker,
            FaceLandmarkerOptions,
            RunningMode,
        )

        self._mp = mp
        self._landmarker = FaceLandmarker.create_from_options(
            FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(task_model.resolve())),
                running_mode=RunningMode.IMAGE,
                num_faces=2,
                output_face_blendshapes=False,
                output_facial_transformation_matrixes=True,
            )
        )
        self.model_revision = f"mediapipe=={mp.__version__}:{actual_hash}"
        self._task_model = task_model.resolve()
        self._model_sha256 = actual_hash

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *unused: object) -> None:
        self.close()

    def close(self) -> None:
        self._landmarker.close()

    def health_check(self) -> dict[str, object]:
        return {
            "status": "ready",
            "model_path": str(self._task_model),
            "model_sha256": self._model_sha256,
            "model_revision": self.model_revision,
            "device": "cpu",
        }

    def _detect(self, image_rgb: object) -> Any:
        import numpy as np

        mp_image = self._mp.Image(
            image_format=self._mp.ImageFormat.SRGB,
            data=np.asarray(image_rgb),
        )
        result = self._landmarker.detect(mp_image)
        if len(result.face_landmarks) != 1:
            raise AdapterError(
                "FACE_COUNT_UNSUPPORTED",
                "MediaPipe pair alignment requires exactly one detected face per image; "
                f"detected {len(result.face_landmarks)}",
            )
        return result

    def analyze_pair(
        self, before_bytes: bytes, after_bytes: bytes
    ) -> MediaPipePairResult:
        import io

        import cv2
        import numpy as np
        from PIL import Image

        with Image.open(io.BytesIO(before_bytes)) as image:
            before_mode = image.mode
            before_rgb = image.convert("RGB")
        with Image.open(io.BytesIO(after_bytes)) as image:
            after_mode = image.mode
            after_rgb = image.convert("RGB")

        before_result = self._detect(before_rgb)
        after_result = self._detect(after_rgb)
        before_array = np.asarray(before_rgb)
        after_array = np.asarray(after_rgb)
        before_height, before_width = before_array.shape[:2]
        after_height, after_width = after_array.shape[:2]
        before_points = np.asarray(
            [
                (landmark.x * before_width, landmark.y * before_height)
                for landmark in before_result.face_landmarks[0]
            ],
            dtype=np.float32,
        )
        after_points = np.asarray(
            [
                (landmark.x * after_width, landmark.y * after_height)
                for landmark in after_result.face_landmarks[0]
            ],
            dtype=np.float32,
        )
        affine, _ = cv2.estimateAffinePartial2D(
            before_points,
            after_points,
            method=cv2.LMEDS,
        )
        if affine is None:
            raise AdapterError(
                "ALIGNMENT_FAILED", "could not estimate a similarity transform"
            )

        homogeneous = np.column_stack(
            [before_points, np.ones(len(before_points), dtype=np.float32)]
        )
        aligned_points = homogeneous @ affine.T
        residuals = np.linalg.norm(aligned_points - after_points, axis=1)
        face_extent = np.ptp(after_points, axis=0)
        face_diagonal = float(np.linalg.norm(face_extent))
        if face_diagonal <= 0.0:
            raise AdapterError("ALIGNMENT_FAILED", "detected face extent is empty")
        raw_score = float(np.median(residuals) / face_diagonal)
        risk_score = min(max(raw_score / 0.03, 0.0), 1.0)

        aligned_before = cv2.warpAffine(
            cv2.cvtColor(before_array, cv2.COLOR_RGB2BGR),
            affine,
            (after_width, after_height),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT,
        )
        after_bgr = cv2.cvtColor(after_array, cv2.COLOR_RGB2BGR)
        difference = cv2.absdiff(aligned_before, after_bgr)
        heatmap = cv2.applyColorMap(
            cv2.cvtColor(difference, cv2.COLOR_BGR2GRAY), cv2.COLORMAP_TURBO
        )
        diagnostic = np.concatenate([aligned_before, after_bgr, heatmap], axis=1)
        alignment_png = _encode_png(cast(PNGEncoder, cv2), diagnostic)

        if risk_score >= 0.75:
            strength = "high"
        elif risk_score >= 0.4:
            strength = "medium"
        else:
            strength = "low"
        relation = "supports" if risk_score >= 0.5 else "insufficient"
        matrix = tuple(float(value) for value in affine.reshape(-1))
        raw_output = {
            "schema_version": "mediapipe_pair_raw_v1",
            **(
                {
                    "input_normalization": {
                        "before_mode": before_mode,
                        "after_mode": after_mode,
                        "target_mode": "RGB",
                        "policy": "fully_opaque_alpha_only",
                        "rgb_values_changed": False,
                        "coordinates_changed": False,
                    }
                }
                if "RGBA" in (before_mode, after_mode)
                else {}
            ),
            "before_landmarks": [
                {"x": float(point[0]), "y": float(point[1])} for point in before_points
            ],
            "after_landmarks": [
                {"x": float(point[0]), "y": float(point[1])} for point in after_points
            ],
            "alignment_matrix": list(matrix),
            "output_size": {"width": after_width, "height": after_height},
            "median_residual_normalized": raw_score,
            "risk_score": risk_score,
        }
        raw_output_json = _encode_raw_output(raw_output)
        return MediaPipePairResult(
            raw_geometry_score=raw_score,
            risk_score=risk_score,
            finding=(
                "before/after 人脸相似变换对齐后的关键点归一化中位残差为 "
                f"{raw_score:.6f}"
            ),
            alignment_png=alignment_png,
            raw_output_json=raw_output_json,
            alignment_matrix=matrix,
            output_width=after_width,
            output_height=after_height,
            evidence_strength=strength,
            input_quality="acceptable",
            relation_status=relation,
            limitations=(
                "几何差异可能受姿态、表情、焦距和裁切影响",
                "risk_score 为规则归一化排序分，未经美妆域概率校准",
                "诊断图依次为对齐前图、after 原图和像素差异热力图",
            ),
        )
