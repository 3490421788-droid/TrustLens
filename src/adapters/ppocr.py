"""PP-OCRv6 Adapter with traceable coordinates and transactional artifacts."""

from __future__ import annotations

import io
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, Self, TypedDict

from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError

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

Point = tuple[float, float]
Quadrilateral = tuple[Point, Point, Point, Point]
OCR_LOCK_PATH = Path(__file__).parents[2] / "models" / "member-a-ocr-models.lock.json"
OCR_MODEL_NAMES = ("PP-OCRv6_medium_det", "PP-OCRv6_medium_rec")


class OCRLine(TypedDict):
    """Validated detection and coordinate fields persisted in OCR artifacts."""

    token_id: str
    raw_text: str
    confidence: float
    processed_quad_px: list[list[float]]
    original_display_quad_px: list[list[float]]
    corrected_text: str | None
    effective_text: str
    correction_status: Literal["corrected", "pending", "not_required"]


def verify_ocr_model_snapshot(
    detection_model_dir: Path,
    recognition_model_dir: Path,
    *,
    lock_path: Path = OCR_LOCK_PATH,
) -> str:
    """Verify the complete local OCR file set before Paddle initializes."""

    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        models = lock["models"]
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        raise AdapterError(
            "MODEL_LOCK_INVALID", "PP-OCRv6 model lock cannot be read"
        ) from error
    if not isinstance(models, list):
        raise AdapterError("MODEL_LOCK_INVALID", "PP-OCRv6 models lock must be a list")
    model_records = {
        item.get("name"): item
        for item in models
        if isinstance(item, dict) and isinstance(item.get("name"), str)
    }
    if set(model_records) != set(OCR_MODEL_NAMES):
        raise AdapterError(
            "MODEL_LOCK_INVALID", "PP-OCRv6 model lock names are incomplete"
        )

    verified_parts: list[str] = []
    for model_name, model_root in zip(
        OCR_MODEL_NAMES,
        (detection_model_dir.resolve(), recognition_model_dir.resolve()),
        strict=True,
    ):
        if not model_root.is_dir():
            raise AdapterError(
                "MODEL_NOT_AVAILABLE",
                f"PP-OCRv6 model directory does not exist: {model_root}",
            )
        files = model_records[model_name].get("files")
        if not isinstance(files, list) or not files:
            raise AdapterError(
                "MODEL_LOCK_INVALID", f"PP-OCRv6 lock has no files for {model_name}"
            )
        expected: dict[str, tuple[int, str]] = {}
        for item in files:
            if not isinstance(item, dict):
                raise AdapterError("MODEL_LOCK_INVALID", "OCR file lock is invalid")
            relative = item.get("path")
            size = item.get("bytes")
            expected_hash = item.get("sha256")
            relative_path = Path(relative) if isinstance(relative, str) else Path("..")
            if (
                not relative
                or relative_path.is_absolute()
                or ".." in relative_path.parts
                or isinstance(size, bool)
                or not isinstance(size, int)
                or size < 0
                or not isinstance(expected_hash, str)
                or len(expected_hash) != 64
                or any(
                    character not in "0123456789abcdef" for character in expected_hash
                )
            ):
                raise AdapterError("MODEL_LOCK_INVALID", "OCR file lock is invalid")
            expected[relative_path.as_posix()] = (size, expected_hash)
        if len(expected) != len(files):
            raise AdapterError(
                "MODEL_LOCK_INVALID", "OCR file lock contains duplicate paths"
            )
        actual = {
            path.relative_to(model_root).as_posix()
            for path in model_root.rglob("*")
            if path.is_file()
        }
        if actual != set(expected):
            raise AdapterError(
                "MODEL_FILE_SET_MISMATCH",
                f"PP-OCRv6 {model_name} file set differs from lock",
            )
        for relative, (expected_size, expected_hash) in sorted(expected.items()):
            path = model_root / relative
            if (
                path.stat().st_size != expected_size
                or sha256_file(path) != expected_hash
            ):
                raise AdapterError(
                    "MODEL_HASH_MISMATCH",
                    f"PP-OCRv6 file does not match lock: {model_name}/{relative}",
                )
            verified_parts.append(f"{model_name}/{relative}:{expected_hash}")
    canonical_lock = json.dumps(
        lock, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return (
        f"paddleocr==3.7.0:lock={sha256_bytes(canonical_lock)}:"
        f"files={len(verified_parts)}"
    )


@dataclass(frozen=True)
class OCRDetection:
    """One backend OCR line in the exact pixel space sent to the model."""

    text: str
    confidence: float
    quad: Quadrilateral

    def __post_init__(self) -> None:
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("OCR text must be a non-empty string")
        if (
            isinstance(self.confidence, bool)
            or not isinstance(self.confidence, (int, float))
            or not math.isfinite(float(self.confidence))
            or not 0.0 <= float(self.confidence) <= 1.0
        ):
            raise ValueError("OCR confidence must be a finite number in [0, 1]")
        if len(self.quad) != 4:
            raise ValueError("OCR quadrilateral must contain exactly four points")
        for point in self.quad:
            if len(point) != 2 or any(
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(float(value))
                for value in point
            ):
                raise ValueError("OCR quadrilateral points must be finite x/y pairs")


@dataclass(frozen=True)
class OCRResult:
    detections: tuple[OCRDetection, ...]
    discarded_blank_lines: int = 0


class OCRBackend(Protocol):
    model_revision: str

    def analyze(self, image_bgr: object) -> OCRResult:
        """Analyze one BGR image and return coordinates in that input space."""

    def health_check(self) -> dict[str, object]:
        """Return backend availability and model identity."""

    def close(self) -> None:
        """Release native backend resources."""


def _select_image(case: Case, target_image_id: str) -> CaseImage:
    matches = [image for image in case.post.images if image.image_id == target_image_id]
    if len(matches) != 1:
        raise AdapterError(
            "TARGET_NOT_FOUND",
            f"OCR target image does not exist in Case: {target_image_id}",
        )
    return matches[0]


def _validate_correction_input(corrections: Mapping[str, str]) -> None:
    for token_id, text in corrections.items():
        if not isinstance(token_id, str) or not token_id.strip():
            raise AdapterError(
                "OCR_CORRECTION_INVALID", "correction token ID must be non-empty"
            )
        if not isinstance(text, str) or not text.strip():
            raise AdapterError(
                "OCR_CORRECTION_INVALID",
                f"correction text must be non-empty: {token_id}",
            )


def _scaled_size(width: int, height: int, max_side_length: int) -> tuple[int, int]:
    longest = max(width, height)
    if longest <= max_side_length:
        return width, height
    scale = max_side_length / longest
    return max(1, round(width * scale)), max(1, round(height * scale))


def _map_quad(
    quad: Quadrilateral,
    *,
    processed_width: int,
    processed_height: int,
    display_width: int,
    display_height: int,
) -> Quadrilateral:
    mapped: list[Point] = []
    for x_value, y_value in quad:
        x = float(x_value)
        y = float(y_value)
        if not 0.0 <= x <= processed_width or not 0.0 <= y <= processed_height:
            raise AdapterError(
                "OCR_OUTPUT_INVALID",
                "OCR quadrilateral lies outside the processed image",
            )
        mapped.append(
            (
                x * display_width / processed_width,
                y * display_height / processed_height,
            )
        )
    return tuple(mapped)  # type: ignore[return-value]


def _quad_json(quad: Quadrilateral) -> list[list[float]]:
    return [[round(float(x), 6), round(float(y), 6)] for x, y in quad]


def _encode_json(payload: dict[str, object]) -> bytes:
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
            "ARTIFACT_WRITE_FAILED", "could not encode OCR raw output JSON"
        ) from exc


def _encode_overlay(
    display_image: Image.Image,
    lines: list[OCRLine],
) -> bytes:
    overlay = display_image.convert("RGB").copy()
    draw = ImageDraw.Draw(overlay)
    line_width = max(2, round(max(overlay.size) / 500))
    for line in lines:
        points = [tuple(point) for point in line["original_display_quad_px"]]
        status = line["correction_status"]
        color = (0, 145, 90)
        if status == "pending":
            color = (235, 165, 0)
        elif status == "corrected":
            color = (0, 120, 215)
        draw.line([*points, points[0]], fill=color, width=line_width, joint="curve")
    buffer = io.BytesIO()
    try:
        overlay.save(buffer, format="PNG", optimize=False)
    except (OSError, ValueError) as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "could not encode OCR overlay PNG"
        ) from exc
    return buffer.getvalue()


class PPOCRAdapter:
    """Run OCR for one Case image and emit one Evidence 1.1 snapshot."""

    def __init__(
        self,
        backend: OCRBackend,
        *,
        confidence_threshold: float = 0.8,
        max_side_length: int = 2048,
    ) -> None:
        if (
            isinstance(confidence_threshold, bool)
            or not isinstance(confidence_threshold, (int, float))
            or not math.isfinite(float(confidence_threshold))
            or not 0.0 < float(confidence_threshold) <= 1.0
        ):
            raise ValueError("confidence_threshold must be in (0, 1]")
        if (
            isinstance(max_side_length, bool)
            or not isinstance(max_side_length, int)
            or max_side_length < 32
        ):
            raise ValueError("max_side_length must be an integer >= 32")
        self._backend = backend
        self._confidence_threshold = float(confidence_threshold)
        self._max_side_length = max_side_length

    def analyze(
        self,
        case: Case,
        run_context: AdapterRunContext,
        *,
        target_image_id: str,
        corrections: Mapping[str, str] | None = None,
    ) -> list[Evidence]:
        if run_context.run.case_id != case.case_id:
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                f"run {run_context.run.run_id} does not belong to case {case.case_id}",
            )
        correction_map = dict(corrections or {})
        _validate_correction_input(correction_map)
        case_image = _select_image(case, target_image_id)
        input_path = run_context.resolve_input(case_image.path)
        try:
            input_bytes = input_path.read_bytes()
        except OSError as exc:
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                f"OCR input cannot be read: {case_image.path}",
            ) from exc
        if sha256_bytes(input_bytes) != case_image.sha256:
            raise AdapterError(
                "INPUT_HASH_MISMATCH",
                f"image {case_image.image_id} does not match CaseImage.sha256",
            )

        try:
            with Image.open(io.BytesIO(input_bytes)) as source:
                source.load()
                stored_size = source.size
                source_mode = source.mode
                orientation = int(source.getexif().get(274, 1))
                display_image = ImageOps.exif_transpose(source)
                display_image.load()
        except (OSError, UnidentifiedImageError, ValueError) as exc:
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                f"OCR input is not a decodable image: {case_image.path}",
            ) from exc

        transform_chain: list[dict[str, object]] = []
        if orientation != 1:
            transform_chain.append(
                {"operation": "exif_transpose", "orientation": orientation}
            )
        if display_image.mode != "RGB":
            transform_chain.append(
                {
                    "operation": "color_convert",
                    "source_mode": source_mode,
                    "target_mode": "RGB",
                }
            )
            display_image = display_image.convert("RGB")
        else:
            display_image = display_image.copy()

        display_width, display_height = display_image.size
        processed_width, processed_height = _scaled_size(
            display_width,
            display_height,
            self._max_side_length,
        )
        processed_image = display_image
        if (processed_width, processed_height) != display_image.size:
            processed_image = display_image.resize(
                (processed_width, processed_height),
                Image.Resampling.LANCZOS,
            )
            transform_chain.append(
                {
                    "operation": "resize",
                    "size": {
                        "width": processed_width,
                        "height": processed_height,
                    },
                    "interpolation": "lanczos",
                    "keep_aspect_ratio": True,
                    "antialias": True,
                }
            )
        transform_chain.append(
            {
                "operation": "color_convert",
                "source_mode": "RGB",
                "target_mode": "BGR",
            }
        )

        try:
            import numpy as np

            image_bgr = np.asarray(processed_image)[:, :, ::-1].copy()
            result = self._backend.analyze(image_bgr)
        except AdapterError:
            raise
        except Exception as exc:
            raise AdapterError(
                "OCR_INFERENCE_FAILED", "PP-OCRv6 inference failed"
            ) from exc
        if not isinstance(result, OCRResult):
            raise AdapterError(
                "OCR_OUTPUT_INVALID", "OCR backend did not return OCRResult"
            )

        sorted_detections = sorted(
            result.detections,
            key=lambda item: (
                min(point[1] for point in item.quad),
                min(point[0] for point in item.quad),
            ),
        )
        lines: list[OCRLine] = []
        low_confidence_ids: set[str] = set()
        for index, detection in enumerate(sorted_detections, start=1):
            if not isinstance(detection, OCRDetection):
                raise AdapterError(
                    "OCR_OUTPUT_INVALID", "OCR backend returned an invalid detection"
                )
            token_id = f"ocr_{index:03d}"
            mapped_quad = _map_quad(
                detection.quad,
                processed_width=processed_width,
                processed_height=processed_height,
                display_width=display_width,
                display_height=display_height,
            )
            confidence = float(detection.confidence)
            is_low_confidence = confidence < self._confidence_threshold
            if is_low_confidence:
                low_confidence_ids.add(token_id)
            corrected_text = correction_map.get(token_id)
            if corrected_text is not None and not is_low_confidence:
                raise AdapterError(
                    "OCR_CORRECTION_INVALID",
                    f"correction is only allowed for low-confidence text: {token_id}",
                )
            lines.append(
                {
                    "token_id": token_id,
                    "raw_text": detection.text,
                    "confidence": confidence,
                    "processed_quad_px": _quad_json(detection.quad),
                    "original_display_quad_px": _quad_json(mapped_quad),
                    "corrected_text": (
                        corrected_text.strip() if corrected_text is not None else None
                    ),
                    "effective_text": (
                        corrected_text.strip()
                        if corrected_text is not None
                        else detection.text
                    ),
                    "correction_status": (
                        "corrected"
                        if corrected_text is not None
                        else "pending"
                        if is_low_confidence
                        else "not_required"
                    ),
                }
            )

        unknown_corrections = set(correction_map) - low_confidence_ids
        if unknown_corrections:
            token_id = min(unknown_corrections)
            raise AdapterError(
                "OCR_CORRECTION_INVALID",
                f"correction does not reference low-confidence OCR text: {token_id}",
            )

        pending_count = sum(line["correction_status"] == "pending" for line in lines)
        requires_review = not lines or pending_count > 0
        raw_score = (
            sum(float(line["confidence"]) for line in lines) / len(lines)
            if lines
            else 0.0
        )
        raw_payload: dict[str, object] = {
            "schema_version": "ppocr_raw_v1",
            "target_image_id": case_image.image_id,
            "input_sha256": case_image.sha256,
            "stored_size": {"width": stored_size[0], "height": stored_size[1]},
            "display_size": {"width": display_width, "height": display_height},
            "processed_size": {
                "width": processed_width,
                "height": processed_height,
            },
            "coordinate_space": "original_display_image_px",
            "confidence_threshold": self._confidence_threshold,
            "requires_human_review": requires_review,
            "discarded_blank_lines": result.discarded_blank_lines,
            "lines": lines,
        }
        raw_output_json = _encode_json(raw_payload)
        overlay_png = _encode_overlay(display_image, lines)
        artifact_directory = run_context.artifact_directory(case.case_id)
        artifact_payloads = {
            "ocr_overlay.png": overlay_png,
            "ocr_raw_output.json": raw_output_json,
        }
        artifact_hashes = {
            name: sha256_bytes(payload) for name, payload in artifact_payloads.items()
        }
        overlay_path = artifact_directory / "ocr_overlay.png"
        raw_path = artifact_directory / "ocr_raw_output.json"

        if not lines:
            finding = "PP-OCRv6 未提取到可用文字，需要使用用户提供文本继续分析"
        elif pending_count:
            finding = (
                f"PP-OCRv6 提取 {len(lines)} 个文本框，其中 {pending_count} 个"
                "低置信度文本待人工校正"
            )
        else:
            finding = f"PP-OCRv6 提取 {len(lines)} 个可追溯文本框"
        evidence_strength = (
            "low" if requires_review else "high" if raw_score >= 0.9 else "medium"
        )
        limitations = [
            "OCR 仅提取文字和坐标，不证明文字宣称真实",
            "坐标以 EXIF 校正后的原始显示图像像素空间记录",
        ]
        if requires_review:
            limitations.append("无文字或低置信度文字未校正，不得进入高风险宣称结论")
        if result.discarded_blank_lines:
            limitations.append(
                f"OCR 返回的 {result.discarded_blank_lines} 个空文本行已忽略，不作为文字证据"
            )

        evidence = Evidence.model_validate(
            {
                "schema_version": "1.1",
                "evidence_id": run_context.evidence_id,
                "case_id": case.case_id,
                "run_id": run_context.run.run_id,
                "dimension": "content_parsing",
                "finding": finding,
                "producer": {
                    "method": "ppocr_v6_adapter_v1",
                    "model_name": "PP-OCRv6",
                    "model_revision": self._backend.model_revision,
                    "role": "traceable_text_extraction",
                    "preprocess_version": "ppocr_original_coordinate_pipeline_v1",
                },
                "score": {
                    "raw_score": raw_score,
                    "calibrated_score": None,
                    "risk_score": 0.0,
                    "evidence_strength": evidence_strength,
                    "input_quality": "degraded" if requires_review else "acceptable",
                    "threshold_version": "ppocr_confidence_v1",
                },
                "provenance": {
                    "input_sha256": case_image.sha256,
                    "artifacts": [
                        {
                            "artifact_id": "art_ocr_overlay",
                            "kind": "visualization",
                            "path": overlay_path.as_posix(),
                            "sha256": artifact_hashes["ocr_overlay.png"],
                            "media_type": "image/png",
                        },
                        {
                            "artifact_id": "art_ocr_raw_output",
                            "kind": "raw_output",
                            "path": raw_path.as_posix(),
                            "sha256": artifact_hashes["ocr_raw_output.json"],
                            "media_type": "application/json",
                        },
                    ],
                    "source_refs": [
                        {
                            "target_type": "image",
                            "target_id": case_image.image_id,
                            "sha256": case_image.sha256,
                        }
                    ],
                },
                "localization": {
                    "target_type": "image",
                    "target_id": case_image.image_id,
                    "coordinate_space": "original_display_image_px",
                    "mask_artifact_id": None,
                    "text_span": None,
                    "comment_ids": [],
                    "transform_chain": transform_chain,
                },
                "relation": {
                    "status": "insufficient",
                    "claim_ids": list(run_context.claim_ids),
                },
                "limitations": limitations,
                "created_at": run_context.created_at,
            }
        )
        validate_evidence_context(case, run_context.run, [evidence])
        write_artifact_set(
            output_root=run_context.resolved_output_root,
            directory=artifact_directory,
            payloads=artifact_payloads,
            overwrite=run_context.allow_artifact_overwrite,
            post_publish_validate=lambda: validate_evidence_artifacts(
                evidence, run_context.resolved_output_root
            ),
        )
        return [evidence]

    def health_check(self) -> dict[str, object]:
        return self._backend.health_check()

    def model_info(self) -> dict[str, str]:
        return {
            "name": "PP-OCRv6",
            "revision": self._backend.model_revision,
            "profile": "local_fallback",
            "license": "Apache-2.0 code; local candidate weights pending manifest freeze",
        }


class PaddleOCRBackend:
    """Lazy-imported PaddleOCR 3.x backend using explicit local model paths."""

    def __init__(
        self,
        *,
        detection_model_dir: Path,
        recognition_model_dir: Path,
        lock_path: Path = OCR_LOCK_PATH,
    ) -> None:
        model_revision = verify_ocr_model_snapshot(
            detection_model_dir, recognition_model_dir, lock_path=lock_path
        )
        try:
            # PaddleOCR ships no typing marker; only this external import is untyped.
            from paddleocr import PaddleOCR  # type: ignore[import-untyped]

            self._pipeline = PaddleOCR(
                text_detection_model_dir=str(detection_model_dir.resolve()),
                text_recognition_model_dir=str(recognition_model_dir.resolve()),
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
                enable_mkldnn=False,
                device="cpu",
            )
        except Exception as exc:
            raise AdapterError(
                "MODEL_LOAD_FAILED", "could not initialize local PP-OCRv6 models"
            ) from exc
        self._detection_model_dir = detection_model_dir.resolve()
        self._recognition_model_dir = recognition_model_dir.resolve()
        self.model_revision = model_revision

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *unused: object) -> None:
        self.close()

    def analyze(self, image_bgr: object) -> OCRResult:
        try:
            results = self._pipeline.predict(
                image_bgr,
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
        except Exception as exc:
            raise AdapterError(
                "OCR_INFERENCE_FAILED", "PP-OCRv6 predict call failed"
            ) from exc
        if len(results) != 1:
            raise AdapterError(
                "OCR_OUTPUT_INVALID",
                f"PP-OCRv6 returned {len(results)} page results for one image",
            )
        result = results[0]
        try:
            texts = list(result["rec_texts"])
            scores = list(result["rec_scores"])
            polygons = list(result["rec_polys"])
        except (KeyError, TypeError, ValueError) as exc:
            raise AdapterError(
                "OCR_OUTPUT_INVALID", "PP-OCRv6 result is missing OCR arrays"
            ) from exc
        if not (len(texts) == len(scores) == len(polygons)):
            raise AdapterError(
                "OCR_OUTPUT_INVALID", "PP-OCRv6 OCR arrays have different lengths"
            )
        detections: list[OCRDetection] = []
        discarded_blank_lines = 0
        for text, score, polygon in zip(texts, scores, polygons, strict=True):
            if isinstance(text, str) and not text.strip():
                discarded_blank_lines += 1
                continue
            try:
                if not isinstance(text, str):
                    raise TypeError("OCR text must be a string")
                quad = tuple(
                    (float(point[0]), float(point[1])) for point in list(polygon)
                )
                detections.append(
                    OCRDetection(
                        text=text,
                        confidence=float(score),
                        quad=quad,  # type: ignore[arg-type]
                    )
                )
            except (IndexError, TypeError, ValueError) as exc:
                raise AdapterError(
                    "OCR_OUTPUT_INVALID", "PP-OCRv6 returned an invalid OCR line"
                ) from exc
        return OCRResult(
            detections=tuple(detections), discarded_blank_lines=discarded_blank_lines
        )

    def health_check(self) -> dict[str, object]:
        return {
            "status": "ready",
            "model_revision": self.model_revision,
            "device": "cpu",
            "enable_mkldnn": False,
            "detection_model_dir": str(self._detection_model_dir),
            "recognition_model_dir": str(self._recognition_model_dir),
        }

    def close(self) -> None:
        return None
