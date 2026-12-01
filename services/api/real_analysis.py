"""进程隔离的 TrustLens 联合证据分析。"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Protocol
from uuid import uuid4

from src.adapters import AdapterError, validate_evidence_artifacts
from src.schemas import (
    Case,
    Evidence,
    Report,
    Run,
    validate_evidence_context,
    validate_report_references,
    validate_run_evidence_references,
)
from src.schemas.common import is_safe_identifier

from .config import ApiSettings

LOGGER = logging.getLogger(__name__)


class RealAnalysisError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class AnalysisRunner(Protocol):
    def analyze(
        self,
        case: Case,
        *,
        now: datetime,
    ) -> tuple[Run, tuple[Evidence, ...], Report]: ...

    def rollback_artifacts(self, evidence_list: tuple[Evidence, ...]) -> None: ...

    def finalize_artifacts(self, evidence_list: tuple[Evidence, ...]) -> None: ...


@dataclass(frozen=True)
class _ModuleResult:
    evidence: Evidence
    started_at: datetime
    finished_at: datetime
    duration_ms: int
    fallback_used: bool = False
    retry_count: int = 0


@dataclass(frozen=True)
class _ModuleFailure:
    started_at: datetime
    finished_at: datetime
    duration_ms: int
    failure_code: str
    status: str = "failed"


class RealAnalysisRunner:
    """在隔离的 Python 环境中运行真实 Adapter 并聚合合同快照。"""

    def __init__(self, settings: ApiSettings) -> None:
        self._settings = settings
        self._project_root = Path(__file__).resolve().parents[2]
        self._rollback_lock = Lock()
        self._candidate_lock = Lock()
        self._candidate_requests = 0
        self._candidate_active = False
        self._pending_rollbacks: dict[
            tuple[tuple[str, str], ...], tuple[Path, ...]
        ] = {}

    def analyze(
        self,
        case: Case,
        *,
        now: datetime,
    ) -> tuple[Run, tuple[Evidence, ...], Report]:
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("now must include a timezone offset")

        candidate_claimed = self._claim_candidate_budget()
        try:
            return self._analyze(case, now=now)
        finally:
            if candidate_claimed:
                with self._candidate_lock:
                    self._candidate_active = False

    def _analyze(
        self,
        case: Case,
        *,
        now: datetime,
    ) -> tuple[Run, tuple[Evidence, ...], Report]:
        run_id = f"run_{uuid4().hex}"
        report_id = f"report_{uuid4().hex}"
        ocr_evidence_id = f"EV_OCR_{uuid4().hex}"
        face_evidence_id = f"EV_FACE_{uuid4().hex}"
        iml_vit_evidence_id = (
            f"EV_IML_{uuid4().hex}" if self._settings.iml_vit_enabled else None
        )
        co_spy_evidence_id = (
            f"EV_COSPY_{uuid4().hex}" if self._settings.co_spy_enabled else None
        )
        aide_evidence_id = (
            f"EV_AIDE_{uuid4().hex}" if self._settings.aide_enabled else None
        )
        review_evidence_id = f"EV_REVIEW_{uuid4().hex}" if case.comments else None
        rag_evidence_id = (
            f"EV_RAG_{uuid4().hex}" if self._settings.rag_enabled else None
        )
        xmodal_evidence_id = (
            f"EV_XMODAL_{uuid4().hex}" if self._settings.xmodal_enabled else None
        )
        single_image = len(case.post.images) == 1
        target_image_id = self._select_ocr_target(case)
        active_run = self._build_active_run(case.case_id, run_id, now)
        owned_artifact_directories: list[Path] = []
        try:
            case_root = self._resolve_case_root(case.case_id)
            output_root = self._settings.artifact_root.resolve()
            evidence_directories = {
                "ocr": self._resolve_artifact_directory(case.case_id, ocr_evidence_id),
                "face": self._resolve_artifact_directory(
                    case.case_id, face_evidence_id
                ),
            }
            if co_spy_evidence_id is not None:
                evidence_directories["co_spy"] = self._resolve_artifact_directory(
                    case.case_id, co_spy_evidence_id
                )
            if iml_vit_evidence_id is not None:
                evidence_directories["iml_vit"] = self._resolve_artifact_directory(
                    case.case_id, iml_vit_evidence_id
                )
            if aide_evidence_id is not None:
                evidence_directories["aide"] = self._resolve_artifact_directory(
                    case.case_id, aide_evidence_id
                )
            if review_evidence_id is not None:
                evidence_directories["review"] = self._resolve_artifact_directory(
                    case.case_id, review_evidence_id
                )
            if rag_evidence_id is not None:
                evidence_directories["rag"] = self._resolve_artifact_directory(
                    case.case_id, rag_evidence_id
                )
            if xmodal_evidence_id is not None:
                evidence_directories["xmodal"] = self._resolve_artifact_directory(
                    case.case_id, xmodal_evidence_id
                )
            if single_image:
                self._validate_runtime(
                    case_root, require_review=bool(case.comments), require_face=False
                )
            elif case.comments:
                self._validate_runtime(case_root, require_review=True)
            else:
                self._validate_runtime(case_root)
            with tempfile.TemporaryDirectory(prefix="trustlens-int-m1-") as temporary:
                temporary_root = Path(temporary)
                case_path = temporary_root / "case.json"
                run_path = temporary_root / "run.json"
                ocr_output = temporary_root / "evidence_ocr.json"
                face_output = temporary_root / "evidence_face.json"
                face_failure_output = temporary_root / "face_failure.json"
                iml_vit_output = temporary_root / "evidence_iml_vit.json"
                co_spy_output = temporary_root / "evidence_co_spy.json"
                aide_output = temporary_root / "evidence_aide.json"
                review_output = temporary_root / "evidence_review.json"
                rag_output = temporary_root / "evidence_rag.json"
                xmodal_output = temporary_root / "evidence_xmodal.json"
                case_path.write_text(
                    case.model_dump_json(indent=2) + "\n",
                    encoding="utf-8",
                )
                run_path.write_text(
                    active_run.model_dump_json(indent=2) + "\n",
                    encoding="utf-8",
                )

                ocr_claim = self._claim_artifact_directory(evidence_directories["ocr"])
                try:
                    ocr_result = self._run_module(
                        "OCR_RUNNER_FAILED",
                        [
                            str(self._settings.ocr_python.absolute()),
                            str(
                                self._project_root / "scripts" / "run_ppocr_adapter.py"
                            ),
                            "--case",
                            str(case_path),
                            "--run",
                            str(run_path),
                            "--case-root",
                            str(case_root),
                            "--output-root",
                            str(output_root),
                            "--target-image-id",
                            target_image_id,
                            "--detection-model-dir",
                            str(self._settings.ocr_detection_model_dir.resolve()),
                            "--recognition-model-dir",
                            str(self._settings.ocr_recognition_model_dir.resolve()),
                            "--evidence-id",
                            ocr_evidence_id,
                            "--created-at",
                            now.isoformat(),
                            "--output",
                            str(ocr_output),
                        ],
                        ocr_output,
                    )
                finally:
                    self._complete_artifact_claim(
                        evidence_directories["ocr"],
                        ocr_claim,
                        owned_artifact_directories,
                    )

                face_result: _ModuleResult | None = None
                face_failure: _ModuleFailure | None = None
                if not single_image:
                    face_claim = self._claim_artifact_directory(
                        evidence_directories["face"]
                    )
                    face_started_at = datetime.now(timezone.utc)
                    face_started_clock = perf_counter()
                    try:
                        face_result = self._run_module(
                            "MEDIAPIPE_RUNNER_FAILED",
                            [
                                str(self._settings.mediapipe_python.absolute()),
                                str(
                                    self._project_root
                                    / "scripts"
                                    / "run_mediapipe_adapter.py"
                                ),
                                "--case",
                                str(case_path),
                                "--run",
                                str(run_path),
                                "--case-root",
                                str(case_root),
                                "--output-root",
                                str(output_root),
                                "--task-model",
                                str(self._settings.mediapipe_task_model.resolve()),
                                "--evidence-id",
                                face_evidence_id,
                                "--created-at",
                                now.isoformat(),
                                "--output",
                                str(face_output),
                                "--failure-output",
                                str(face_failure_output),
                            ],
                            face_output,
                        )
                    except RealAnalysisError as exc:
                        if exc.code not in {
                            "FACE_COUNT_UNSUPPORTED",
                            "MEDIAPIPE_RUNNER_FAILED",
                        }:
                            raise
                        face_failure = _ModuleFailure(
                            started_at=face_started_at,
                            finished_at=datetime.now(timezone.utc),
                            duration_ms=max(
                                0, round((perf_counter() - face_started_clock) * 1000)
                            ),
                            failure_code=exc.code,
                            status=(
                                "timed_out"
                                if exc.message == "model runner timed out"
                                else "failed"
                            ),
                        )
                    finally:
                        self._complete_artifact_claim(
                            evidence_directories["face"],
                            face_claim,
                            owned_artifact_directories,
                        )
                    if face_failure is not None and face_claim is not None:
                        failed_directory = evidence_directories["face"]
                        self._cleanup_artifact_directories((failed_directory,))
                        if failed_directory.exists():
                            raise RealAnalysisError(
                                "ARTIFACT_ROLLBACK_FAILED",
                                "failed face module left unverified artifacts",
                            )
                        if failed_directory in owned_artifact_directories:
                            owned_artifact_directories.remove(failed_directory)

                iml_vit_result: _ModuleResult | None = None
                if iml_vit_evidence_id is not None:
                    iml_vit_claim = self._claim_artifact_directory(
                        evidence_directories["iml_vit"]
                    )
                    try:
                        iml_vit_result = self._run_module(
                            "IML_VIT_RUNNER_FAILED",
                            [
                                str(self._settings.ocr_python.absolute()),
                                str(
                                    self._project_root
                                    / "scripts"
                                    / "run_iml_vit_adapter.py"
                                ),
                                "--case",
                                str(case_path),
                                "--run",
                                str(run_path),
                                "--case-root",
                                str(case_root),
                                "--output-root",
                                str(output_root),
                                "--python-executable",
                                str(self._settings.iml_vit_python.absolute()),
                                "--source-root",
                                str(self._settings.iml_vit_source_root.resolve()),
                                "--checkpoint",
                                str(self._settings.iml_vit_checkpoint.resolve()),
                                "--target-image-id",
                                target_image_id,
                                "--evidence-id",
                                iml_vit_evidence_id,
                                "--created-at",
                                now.isoformat(),
                                "--output",
                                str(iml_vit_output),
                            ],
                            iml_vit_output,
                        )
                    finally:
                        self._complete_artifact_claim(
                            evidence_directories["iml_vit"],
                            iml_vit_claim,
                            owned_artifact_directories,
                        )

                rag_result: _ModuleResult | None = None
                if rag_evidence_id is not None:
                    rag_claim = self._claim_artifact_directory(
                        evidence_directories["rag"]
                    )
                    try:
                        rag_result = self._run_module(
                            "CLAIM_RAG_RUNNER_FAILED",
                            [
                                str(self._settings.rag_python.absolute()),
                                str(
                                    self._project_root
                                    / "scripts"
                                    / "run_claim_rag_adapter.py"
                                ),
                                "--case",
                                str(case_path),
                                "--run",
                                str(run_path),
                                "--case-root",
                                str(case_root),
                                "--output-root",
                                str(output_root),
                                "--kb-root",
                                str(self._settings.rag_kb_root.resolve()),
                                "--model-root",
                                str(self._settings.rag_model_root.resolve()),
                                "--evidence-id",
                                rag_evidence_id,
                                "--created-at",
                                now.isoformat(),
                                "--output",
                                str(rag_output),
                            ],
                            rag_output,
                        )
                        rag_result = replace(
                            rag_result,
                            fallback_used=self._rag_fallback_used(
                                rag_result.evidence,
                                output_root,
                            ),
                        )
                    finally:
                        self._complete_artifact_claim(
                            evidence_directories["rag"],
                            rag_claim,
                            owned_artifact_directories,
                        )

                co_spy_result: _ModuleResult | None = None
                if co_spy_evidence_id is not None:
                    co_spy_claim = self._claim_artifact_directory(
                        evidence_directories["co_spy"]
                    )
                    try:
                        model_root = self._settings.co_spy_model_root.resolve()
                        co_spy_result = self._run_module(
                            "CO_SPY_RUNNER_FAILED",
                            [
                                str(self._settings.ocr_python.absolute()),
                                str(
                                    self._project_root
                                    / "scripts"
                                    / "run_co_spy_adapter.py"
                                ),
                                "--case",
                                str(case_path),
                                "--run",
                                str(run_path),
                                "--case-root",
                                str(case_root),
                                "--output-root",
                                str(output_root),
                                "--python-executable",
                                str(self._settings.co_spy_python.absolute()),
                                "--source-root",
                                str(self._settings.co_spy_source_root.resolve()),
                                "--semantic-weights",
                                str(model_root / "weights/progan/semantic_weights.pth"),
                                "--artifact-weights",
                                str(model_root / "weights/progan/artifact_weights.pth"),
                                "--fusion-weights",
                                str(model_root / "weights/progan/fusion_weights.pth"),
                                "--clip-model-root",
                                str(
                                    model_root
                                    / "base-models/openai-clip-vit-large-patch14"
                                ),
                                "--target-image-id",
                                target_image_id,
                                "--evidence-id",
                                co_spy_evidence_id,
                                "--created-at",
                                now.isoformat(),
                                "--output",
                                str(co_spy_output),
                            ],
                            co_spy_output,
                        )
                    finally:
                        self._complete_artifact_claim(
                            evidence_directories["co_spy"],
                            co_spy_claim,
                            owned_artifact_directories,
                        )

                aide_result: _ModuleResult | None = None
                if aide_evidence_id is not None:
                    aide_claim = self._claim_artifact_directory(
                        evidence_directories["aide"]
                    )
                    try:
                        aide_result = self._run_module(
                            "AIDE_RUNNER_FAILED",
                            [
                                str(self._settings.ocr_python.absolute()),
                                str(
                                    self._project_root
                                    / "scripts"
                                    / "run_aide_adapter.py"
                                ),
                                "--case",
                                str(case_path),
                                "--run",
                                str(run_path),
                                "--case-root",
                                str(case_root),
                                "--output-root",
                                str(output_root),
                                "--python-executable",
                                str(self._settings.aide_python.absolute()),
                                "--source-root",
                                str(self._settings.aide_source_root.resolve()),
                                "--checkpoint",
                                str(self._settings.aide_checkpoint.resolve()),
                                "--target-image-id",
                                target_image_id,
                                "--evidence-id",
                                aide_evidence_id,
                                "--created-at",
                                now.isoformat(),
                                "--output",
                                str(aide_output),
                            ],
                            aide_output,
                        )
                    finally:
                        self._complete_artifact_claim(
                            evidence_directories["aide"],
                            aide_claim,
                            owned_artifact_directories,
                        )

                review_result: _ModuleResult | None = None
                if review_evidence_id is not None:
                    review_claim = self._claim_artifact_directory(
                        evidence_directories["review"]
                    )
                    try:
                        review_result = self._run_module(
                            "REVIEW_RUNNER_FAILED",
                            [
                                str(self._settings.review_python.absolute()),
                                str(
                                    self._project_root
                                    / "scripts"
                                    / "run_review_adapter.py"
                                ),
                                "--case",
                                str(case_path),
                                "--run",
                                str(run_path),
                                "--case-root",
                                str(case_root),
                                "--output-root",
                                str(output_root),
                                "--model-dir",
                                str(self._settings.review_model_dir.resolve()),
                                "--device",
                                self._settings.review_device,
                                "--evidence-id",
                                review_evidence_id,
                                "--created-at",
                                now.isoformat(),
                                "--output",
                                str(review_output),
                            ],
                            review_output,
                        )
                    finally:
                        self._complete_artifact_claim(
                            evidence_directories["review"],
                            review_claim,
                            owned_artifact_directories,
                        )

                xmodal_result: _ModuleResult | None = None
                if xmodal_evidence_id is not None and (
                    face_result is not None or single_image
                ):
                    xmodal_claim = self._claim_artifact_directory(
                        evidence_directories["xmodal"]
                    )
                    try:
                        upstream_outputs = [ocr_output]
                        if face_result is not None:
                            upstream_outputs.append(face_output)
                        if iml_vit_result is not None:
                            upstream_outputs.append(iml_vit_output)
                        if rag_result is not None:
                            upstream_outputs.append(rag_output)
                        if co_spy_result is not None:
                            upstream_outputs.append(co_spy_output)
                        if aide_result is not None:
                            upstream_outputs.append(aide_output)
                        if review_result is not None:
                            upstream_outputs.append(review_output)
                        upstream_arguments = [
                            argument
                            for path in upstream_outputs
                            for argument in ("--upstream-evidence", str(path))
                        ]
                        xmodal_result = self._run_module(
                            "XMODAL_RUNNER_FAILED",
                            [
                                str(self._settings.xmodal_python.absolute()),
                                str(
                                    self._project_root
                                    / "scripts"
                                    / "run_xmodal_adapter.py"
                                ),
                                "--case",
                                str(case_path),
                                "--run",
                                str(run_path),
                                "--case-root",
                                str(case_root),
                                "--output-root",
                                str(output_root),
                                "--target-image-id",
                                target_image_id,
                                "--siglip-model",
                                str(self._settings.xmodal_siglip_model.resolve()),
                                "--qwen-model",
                                str(self._xmodal_model_root().resolve()),
                                *self._candidate_arguments(),
                                *upstream_arguments,
                                "--evidence-id",
                                xmodal_evidence_id,
                                "--created-at",
                                now.isoformat(),
                                "--output",
                                str(xmodal_output),
                            ],
                            xmodal_output,
                        )
                        fallback_used, retry_count = self._xmodal_review_status(
                            xmodal_result.evidence, output_root
                        )
                        xmodal_result = replace(
                            xmodal_result,
                            fallback_used=fallback_used,
                            retry_count=retry_count,
                        )
                    finally:
                        self._complete_artifact_claim(
                            evidence_directories["xmodal"],
                            xmodal_claim,
                            owned_artifact_directories,
                        )

            module_results = [ocr_result]
            if face_result is not None:
                module_results.append(face_result)
            if iml_vit_result is not None:
                module_results.append(iml_vit_result)
            if rag_result is not None:
                module_results.append(rag_result)
            if co_spy_result is not None:
                module_results.append(co_spy_result)
            if aide_result is not None:
                module_results.append(aide_result)
            if review_result is not None:
                module_results.append(review_result)
            if xmodal_result is not None:
                module_results.append(xmodal_result)
            evidence_list = tuple(result.evidence for result in module_results)
            finished_at = max(
                [result.finished_at for result in module_results]
                + ([face_failure.finished_at] if face_failure is not None else [])
            )
            duration_ms = max(0, round((finished_at - now).total_seconds() * 1000))
            run = self._build_completed_run(
                active_run,
                report_id=report_id,
                finished_at=finished_at,
                duration_ms=duration_ms,
                ocr=ocr_result,
                face=face_result,
                face_failure=face_failure,
                face_skipped=single_image,
                iml_vit=iml_vit_result,
                rag=rag_result,
                co_spy=co_spy_result,
                aide=aide_result,
                review=review_result,
                xmodal=xmodal_result,
                xmodal_skipped=face_failure is not None
                and xmodal_evidence_id is not None,
                timeout_ms=self._settings.real_analysis_timeout_seconds * 1000,
                xmodal_timeout_ms=self._module_timeout_seconds("XMODAL_RUNNER_FAILED")
                * 1000,
            )
            report = self._build_report(
                case,
                run,
                report_id=report_id,
                evidence_list=evidence_list,
                duration_ms=duration_ms,
            )
            validate_evidence_context(case, run, evidence_list)
            validate_run_evidence_references(run, evidence_list)
            validate_report_references(report, evidence_list)
            for evidence in evidence_list:
                validate_evidence_artifacts(evidence, output_root)
            self._register_pending_rollback(
                evidence_list, tuple(owned_artifact_directories)
            )
            return run, evidence_list, report
        except Exception as exc:
            self._cleanup_artifact_directories(tuple(owned_artifact_directories))
            if isinstance(exc, RealAnalysisError):
                raise
            if isinstance(exc, AdapterError):
                raise RealAnalysisError(exc.code, exc.message) from exc
            raise RealAnalysisError(
                "REAL_ANALYSIS_FAILED",
                "real analysis did not produce valid contract snapshots",
            ) from exc

    def _claim_artifact_directory(self, directory: Path) -> Path | None:
        if directory.exists():
            return None
        directory.parent.mkdir(parents=True, exist_ok=True)
        claim = directory.with_name(f".{directory.name}.claim")
        try:
            claim.mkdir()
        except FileExistsError as exc:
            raise RealAnalysisError(
                "ARTIFACT_EXISTS",
                "artifact directory is reserved by another analysis",
            ) from exc
        if directory.exists():
            claim.rmdir()
            return None
        return claim

    @staticmethod
    def _complete_artifact_claim(
        directory: Path,
        claim: Path | None,
        owned_directories: list[Path],
    ) -> None:
        if claim is None:
            return
        try:
            if directory.exists() and directory not in owned_directories:
                owned_directories.append(directory)
        finally:
            if claim.exists():
                claim.rmdir()

    def rollback_artifacts(self, evidence_list: tuple[Evidence, ...]) -> None:
        key = self._evidence_key(evidence_list)
        with self._rollback_lock:
            directories = self._pending_rollbacks.pop(key, ())
        self._cleanup_artifact_directories(directories)

    def finalize_artifacts(self, evidence_list: tuple[Evidence, ...]) -> None:
        key = self._evidence_key(evidence_list)
        with self._rollback_lock:
            self._pending_rollbacks.pop(key, None)

    def _resolve_case_root(self, case_id: str) -> Path:
        if not is_safe_identifier(case_id):
            raise RealAnalysisError(
                "INPUT_VALIDATION_FAILED",
                "case_id is not safe for a data directory",
            )
        data_root = self._settings.data_root.resolve()
        return self._require_strict_descendant(
            data_root,
            data_root / case_id,
            code="INPUT_VALIDATION_FAILED",
            message="case directory escapes data_root",
        )

    def _artifact_namespace(self) -> Path:
        output_root = self._settings.artifact_root.resolve()
        return self._require_strict_descendant(
            output_root,
            output_root / "artifacts",
            code="ARTIFACT_ROLLBACK_REJECTED",
            message="artifact namespace escapes artifact_root",
        )

    def _resolve_artifact_directory(self, case_id: str, evidence_id: str) -> Path:
        if not is_safe_identifier(case_id) or not is_safe_identifier(evidence_id):
            raise RealAnalysisError(
                "INPUT_VALIDATION_FAILED",
                "case_id or evidence_id is not safe for an artifact directory",
            )
        namespace = self._artifact_namespace()
        return self._require_strict_descendant(
            namespace,
            namespace / case_id / evidence_id,
            code="ARTIFACT_ROLLBACK_REJECTED",
            message="artifact directory escapes artifact namespace",
        )

    @staticmethod
    def _require_strict_descendant(
        root: Path,
        candidate: Path,
        *,
        code: str,
        message: str,
    ) -> Path:
        resolved_root = root.resolve()
        resolved_candidate = candidate.resolve()
        if resolved_candidate == resolved_root or not resolved_candidate.is_relative_to(
            resolved_root
        ):
            raise RealAnalysisError(code, message)
        return resolved_candidate

    @staticmethod
    def _evidence_key(
        evidence_list: tuple[Evidence, ...],
    ) -> tuple[tuple[str, str], ...]:
        return tuple(
            sorted(
                (evidence.case_id, evidence.evidence_id) for evidence in evidence_list
            )
        )

    def _register_pending_rollback(
        self,
        evidence_list: tuple[Evidence, ...],
        directories: tuple[Path, ...],
    ) -> None:
        key = self._evidence_key(evidence_list)
        with self._rollback_lock:
            self._pending_rollbacks[key] = directories

    def _cleanup_artifact_directories(self, directories: tuple[Path, ...]) -> None:
        if not directories:
            return
        try:
            namespace = self._artifact_namespace()
        except RealAnalysisError:
            LOGGER.warning(
                "artifact cleanup rejected an unsafe namespace", exc_info=True
            )
            return
        for directory in directories:
            try:
                guarded = self._require_strict_descendant(
                    namespace,
                    directory,
                    code="ARTIFACT_ROLLBACK_REJECTED",
                    message="artifact cleanup target escapes artifact namespace",
                )
                lexical = Path(os.path.abspath(directory))
                if os.path.normcase(str(lexical)) != os.path.normcase(str(guarded)):
                    raise RealAnalysisError(
                        "ARTIFACT_ROLLBACK_REJECTED",
                        "artifact cleanup target traverses a link or reparse point",
                    )
            except RealAnalysisError:
                LOGGER.warning("artifact cleanup rejected %s", directory, exc_info=True)
                continue
            if guarded.is_dir():
                shutil.rmtree(guarded, ignore_errors=True)

    def _validate_runtime(
        self,
        case_root: Path,
        *,
        require_review: bool = False,
        require_face: bool = True,
    ) -> None:
        required_files = [self._settings.ocr_python]
        if require_face:
            required_files.extend(
                [self._settings.mediapipe_python, self._settings.mediapipe_task_model]
            )
        required_directories = [
            case_root,
            self._settings.ocr_detection_model_dir,
            self._settings.ocr_recognition_model_dir,
        ]
        if require_review:
            required_files.append(self._settings.review_python)
            required_directories.append(self._settings.review_model_dir)
        if self._settings.iml_vit_enabled:
            required_files.extend(
                [self._settings.iml_vit_python, self._settings.iml_vit_checkpoint]
            )
            required_directories.append(self._settings.iml_vit_source_root)
        if self._settings.co_spy_enabled:
            model_root = self._settings.co_spy_model_root
            required_files.extend(
                [
                    self._settings.co_spy_python,
                    model_root / "weights/progan/semantic_weights.pth",
                    model_root / "weights/progan/artifact_weights.pth",
                    model_root / "weights/progan/fusion_weights.pth",
                ]
            )
            required_directories.extend(
                [
                    self._settings.co_spy_source_root,
                    model_root / "base-models/openai-clip-vit-large-patch14",
                ]
            )
        if self._settings.aide_enabled:
            required_files.extend(
                [self._settings.aide_python, self._settings.aide_checkpoint]
            )
            required_directories.append(self._settings.aide_source_root)
        if self._settings.rag_enabled:
            required_files.append(self._settings.rag_python)
            required_directories.extend(
                [
                    self._settings.rag_kb_root,
                    self._settings.rag_model_root / "bge-m3",
                    self._settings.rag_model_root / "bge-reranker-v2-m3",
                    self._settings.rag_model_root / "qwen3.5-4b",
                ]
            )
        if self._settings.xmodal_enabled:
            required_files.append(self._settings.xmodal_python)
            required_directories.extend(
                [
                    self._settings.xmodal_siglip_model,
                    self._xmodal_model_root(),
                ]
            )
        if (
            self._settings.xmodal_enabled
            and self._settings.xmodal_candidate_manifest is not None
        ):
            required_files.append(self._settings.xmodal_candidate_manifest)
        for path in required_files:
            if not path.resolve().is_file():
                raise RealAnalysisError(
                    "MODEL_NOT_AVAILABLE", f"required file is unavailable: {path}"
                )
        for path in required_directories:
            if not path.resolve().is_dir():
                raise RealAnalysisError(
                    "INPUT_VALIDATION_FAILED",
                    f"required directory is unavailable: {path}",
                )

    def _xmodal_model_root(self) -> Path:
        manifest = self._settings.xmodal_candidate_manifest
        if manifest is None:
            return self._settings.xmodal_qwen_model
        from src.adapters.qwen9b_candidate import candidate_model_root

        try:
            return candidate_model_root(manifest)
        except (OSError, ValueError) as exc:
            raise RealAnalysisError(
                "CANDIDATE_CONFIG_INVALID",
                "candidate configuration is unavailable or invalid",
            ) from exc

    def _candidate_arguments(self) -> list[str]:
        manifest = self._settings.xmodal_candidate_manifest
        return (
            ["--candidate-manifest", str(manifest.resolve())]
            if manifest is not None
            else []
        )

    def _claim_candidate_budget(self) -> bool:
        if (
            not self._settings.xmodal_enabled
            or self._settings.xmodal_candidate_manifest is None
        ):
            return False
        with self._candidate_lock:
            limit = self._settings.xmodal_candidate_analysis_limit
            if self._candidate_requests >= limit:
                raise RealAnalysisError(
                    "CANDIDATE_REQUEST_BUDGET_EXHAUSTED",
                    f"candidate process permits {limit} analyses; "
                    "failed attempts remain consumed",
                )
            if self._candidate_active:
                raise RealAnalysisError(
                    "CANDIDATE_ANALYSIS_IN_PROGRESS",
                    "candidate analysis is already running; wait before submitting again",
                )
            self._candidate_requests += 1
            self._candidate_active = True
            return True

    def _module_timeout_seconds(self, failure_code: str) -> int:
        configured = self._settings.real_analysis_timeout_seconds
        if (
            failure_code == "XMODAL_RUNNER_FAILED"
            and self._settings.xmodal_candidate_manifest is not None
        ):
            return min(configured, 180)
        return configured

    @staticmethod
    def _select_ocr_target(case: Case) -> str:
        if len(case.post.images) == 1:
            return case.post.images[0].image_id
        after = [
            image for image in case.post.images if image.role.casefold() == "after"
        ]
        if len(after) != 1:
            raise RealAnalysisError(
                "INPUT_VALIDATION_FAILED",
                "real analysis requires exactly one after image for OCR",
            )
        return after[0].image_id

    @staticmethod
    def _build_active_run(case_id: str, run_id: str, now: datetime) -> Run:
        return Run.model_validate(
            {
                "schema_version": "1.0",
                "run_id": run_id,
                "case_id": case_id,
                "status": "analyzing",
                "runtime_profile": "local_fallback",
                "created_at": now,
                "started_at": now,
                "finished_at": None,
                "duration_ms": None,
                "modules": [],
                "report_id": None,
                "failure_code": None,
            }
        )

    def _run_module(
        self,
        failure_code: str,
        command: list[str],
        output_path: Path,
    ) -> _ModuleResult:
        started_at = datetime.now(timezone.utc)
        started_clock = perf_counter()
        try:
            completed = subprocess.run(
                command,
                cwd=self._project_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self._module_timeout_seconds(failure_code),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RealAnalysisError(failure_code, "model runner timed out") from exc
        except OSError as exc:
            raise RealAnalysisError(
                failure_code, "model runner could not start"
            ) from exc
        finished_at = datetime.now(timezone.utc)
        duration_ms = max(0, round((perf_counter() - started_clock) * 1000))
        if completed.returncode != 0:
            if "--failure-output" in command:
                failure_path = Path(command[command.index("--failure-output") + 1])
                try:
                    failure = json.loads(failure_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    failure = None
                if (
                    isinstance(failure, dict)
                    and set(failure) == {"code"}
                    and isinstance(failure["code"], str)
                    and is_safe_identifier(failure["code"])
                ):
                    code = failure["code"]
                    raise RealAnalysisError(
                        code,
                        "face runner rejected the input or its applicability",
                    )
            raise RealAnalysisError(
                failure_code,
                f"model runner exited with code {completed.returncode}",
            )
        try:
            evidence = Evidence.model_validate_json(output_path.read_text("utf-8"))
        except (OSError, ValueError) as exc:
            raise RealAnalysisError(
                failure_code, "model runner did not emit valid Evidence"
            ) from exc
        return _ModuleResult(evidence, started_at, finished_at, duration_ms)

    @staticmethod
    def _read_hash_closed_json_artifact(
        evidence: Evidence,
        output_root: Path,
        *,
        artifact_id: str,
        failure_code: str,
    ) -> dict[str, object]:
        artifact = next(
            (
                item
                for item in evidence.provenance.artifacts
                if item.artifact_id == artifact_id
            ),
            None,
        )
        if artifact is None:
            raise RealAnalysisError(
                failure_code,
                f"required Artifact reference is missing: {artifact_id}",
            )
        root = output_root.resolve()
        path = (root / Path(*Path(artifact.path).parts)).resolve()
        try:
            path.relative_to(root)
            payload = path.read_bytes()
        except (OSError, ValueError) as exc:
            raise RealAnalysisError(
                failure_code,
                f"Artifact cannot be read safely: {artifact_id}",
            ) from exc
        from src.adapters.base import sha256_bytes

        if sha256_bytes(payload) != artifact.sha256:
            raise RealAnalysisError(
                "DATA_INTEGRITY",
                f"Artifact hash mismatch: {artifact_id}",
            )
        try:
            record = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise RealAnalysisError(
                failure_code,
                f"Artifact is not valid JSON: {artifact_id}",
            ) from exc
        if not isinstance(record, dict):
            raise RealAnalysisError(
                failure_code,
                f"Artifact JSON root must be an object: {artifact_id}",
            )
        return record

    @staticmethod
    def _xmodal_review_status(
        evidence: Evidence, output_root: Path
    ) -> tuple[bool, int]:
        record = RealAnalysisRunner._read_hash_closed_json_artifact(
            evidence,
            output_root,
            artifact_id="art_cross_modal_raw",
            failure_code="XMODAL_RUNNER_FAILED",
        )
        try:
            review = record["review"]
            if not isinstance(review, dict):
                raise TypeError
            fallback_used = review["fallback_used"]
            attempts = review["attempts"]
        except (KeyError, TypeError) as exc:
            raise RealAnalysisError(
                "XMODAL_RUNNER_FAILED",
                "cross-modal raw Artifact lacks review status",
            ) from exc
        if not isinstance(fallback_used, bool):
            raise RealAnalysisError(
                "XMODAL_RUNNER_FAILED",
                "cross-modal fallback status must be boolean",
            )
        if (
            not isinstance(attempts, int)
            or isinstance(attempts, bool)
            or attempts < 0
            or (attempts == 0 and not fallback_used)
        ):
            raise RealAnalysisError(
                "XMODAL_RUNNER_FAILED",
                "cross-modal review attempts must be a valid nonnegative integer",
            )
        return fallback_used, max(attempts - 1, 0)

    @staticmethod
    def _rag_fallback_used(evidence: Evidence, output_root: Path) -> bool:
        record = RealAnalysisRunner._read_hash_closed_json_artifact(
            evidence,
            output_root,
            artifact_id="art_claim_rag_summary",
            failure_code="CLAIM_RAG_RUNNER_FAILED",
        )
        fallback_count = record.get("fallback_count")
        if (
            not isinstance(fallback_count, int)
            or isinstance(fallback_count, bool)
            or fallback_count < 0
        ):
            raise RealAnalysisError(
                "CLAIM_RAG_RUNNER_FAILED",
                "claim RAG summary Artifact has invalid fallback_count",
            )
        return fallback_count > 0

    @staticmethod
    def _build_completed_run(
        active_run: Run,
        *,
        report_id: str,
        finished_at: datetime,
        duration_ms: int,
        ocr: _ModuleResult,
        face: _ModuleResult | None,
        face_failure: _ModuleFailure | None = None,
        face_skipped: bool = False,
        timeout_ms: int,
        iml_vit: _ModuleResult | None = None,
        co_spy: _ModuleResult | None = None,
        aide: _ModuleResult | None = None,
        review: _ModuleResult | None = None,
        rag: _ModuleResult | None = None,
        xmodal: _ModuleResult | None = None,
        xmodal_skipped: bool = False,
        xmodal_timeout_ms: int | None = None,
    ) -> Run:
        modules = [RealAnalysisRunner._completed_module("ppocr_v6", ocr, timeout_ms)]
        if face is not None:
            modules.append(
                RealAnalysisRunner._completed_module("mediapipe_face", face, timeout_ms)
            )
        elif face_failure is not None:
            modules.append(
                RealAnalysisRunner._failed_module(
                    "mediapipe_face", face_failure, timeout_ms
                )
            )
        elif face_skipped:
            modules.append(
                {
                    "module_name": "mediapipe_face",
                    "status": "skipped",
                    "started_at": None,
                    "finished_at": None,
                    "duration_ms": None,
                    "retry_count": 0,
                    "timeout_ms": timeout_ms,
                    "model_profile": "not_applicable_single_image",
                    "failure_code": "FACE_PAIR_NOT_APPLICABLE",
                    "fallback_used": False,
                    "is_precomputed": False,
                    "output_evidence_ids": [],
                }
            )
        if iml_vit is not None:
            modules.append(
                RealAnalysisRunner._completed_module("iml_vit", iml_vit, timeout_ms)
            )
        if rag is not None:
            modules.append(
                RealAnalysisRunner._completed_module(
                    "claim_verification_rag", rag, timeout_ms
                )
            )
        if co_spy is not None:
            modules.append(
                RealAnalysisRunner._completed_module("co_spy", co_spy, timeout_ms)
            )
        if aide is not None:
            modules.append(
                RealAnalysisRunner._completed_module("aide", aide, timeout_ms)
            )
        if review is not None:
            modules.append(
                RealAnalysisRunner._completed_module(
                    "review_forensics", review, timeout_ms
                )
            )
        if xmodal is not None:
            modules.append(
                RealAnalysisRunner._completed_module(
                    "cross_modal",
                    xmodal,
                    xmodal_timeout_ms if xmodal_timeout_ms is not None else timeout_ms,
                )
            )
        elif xmodal_skipped:
            modules.append(
                {
                    "module_name": "cross_modal",
                    "status": "skipped",
                    "started_at": None,
                    "finished_at": None,
                    "duration_ms": None,
                    "retry_count": 0,
                    "timeout_ms": timeout_ms,
                    "model_profile": "upstream_face_required",
                    "failure_code": "UPSTREAM_FACE_UNAVAILABLE",
                    "fallback_used": False,
                    "is_precomputed": False,
                    "output_evidence_ids": [],
                }
            )
        return Run.model_validate(
            {
                **active_run.model_dump(mode="json"),
                "status": "partial_failed" if face_failure is not None else "completed",
                "finished_at": finished_at,
                "duration_ms": duration_ms,
                "report_id": report_id,
                "modules": modules,
            }
        )

    @staticmethod
    def _failed_module(
        module_name: str, failure: _ModuleFailure, timeout_ms: int
    ) -> dict[str, object]:
        return {
            "module_name": module_name,
            "status": failure.status,
            "started_at": failure.started_at,
            "finished_at": failure.finished_at,
            "duration_ms": failure.duration_ms,
            "retry_count": 0,
            "timeout_ms": timeout_ms,
            "model_profile": "mediapipe_face_landmarker",
            "failure_code": failure.failure_code,
            "fallback_used": False,
            "is_precomputed": False,
            "output_evidence_ids": [],
        }

    @staticmethod
    def _completed_module(
        module_name: str, result: _ModuleResult, timeout_ms: int
    ) -> dict[str, object]:
        return {
            "module_name": module_name,
            "status": ("fallback_completed" if result.fallback_used else "completed"),
            "started_at": result.started_at,
            "finished_at": result.finished_at,
            "duration_ms": result.duration_ms,
            "retry_count": result.retry_count,
            "timeout_ms": timeout_ms,
            "model_profile": result.evidence.producer.model_revision,
            "failure_code": None,
            "fallback_used": result.fallback_used,
            "is_precomputed": False,
            "output_evidence_ids": [result.evidence.evidence_id],
        }

    @staticmethod
    def _build_report(
        case: Case,
        run: Run,
        *,
        report_id: str,
        evidence_list: tuple[Evidence, ...],
        duration_ms: int,
    ) -> Report:
        ocr = next(
            item for item in evidence_list if str(item.dimension) == "content_parsing"
        )
        image_evidence = tuple(
            item for item in evidence_list if str(item.dimension) == "image_forensics"
        )
        face = next(
            (
                item
                for item in image_evidence
                if item.producer.method == "mediapipe_alignment_v1"
            ),
            None,
        )
        face_failed = any(
            module.module_name == "mediapipe_face"
            and module.status.value in {"failed", "timed_out"}
            for module in run.modules
        )
        face_skipped = any(
            module.module_name == "mediapipe_face" and module.status.value == "skipped"
            for module in run.modules
        )
        face_unavailable = face_failed or face_skipped
        review = next(
            (
                item
                for item in evidence_list
                if str(item.dimension) == "review_forensics"
            ),
            None,
        )
        cross_modal = next(
            (item for item in evidence_list if str(item.dimension) == "cross_modal"),
            None,
        )
        claim_rag = next(
            (
                item
                for item in evidence_list
                if str(item.dimension) == "claim_verification"
            ),
            None,
        )
        has_conclusive_claim_rag = claim_rag is not None and str(
            claim_rag.relation.status
        ) in {"supports", "contradicts"}
        has_conclusive_cross_modal = cross_modal is not None and str(
            cross_modal.relation.status
        ) in {"supports", "contradicts"}
        conflicting_evidence_ids = [
            item.evidence_id
            for item in (claim_rag, cross_modal)
            if item is not None and str(item.relation.status) == "contradicts"
        ]
        review_risk = (
            review.score.risk_score
            if review is not None and str(review.relation.status) == "supports"
            else 0.0
        )
        supported_aigc_risks = [
            item.score.risk_score
            for item in image_evidence
            if (
                item is not face
                and str(item.relation.status) == "supports"
                and str(item.score.input_quality) == "acceptable"
            )
        ]
        has_degraded_aigc = any(
            item is not face and str(item.score.input_quality) == "degraded"
            for item in image_evidence
        )
        risk_score = max(
            face.score.risk_score if face is not None else 0.0,
            review_risk,
            *supported_aigc_risks,
        )
        image_risk_score = (
            max(item.score.risk_score for item in image_evidence)
            if image_evidence
            else None
        )
        return Report.model_validate(
            {
                "schema_version": "1.0",
                "report_id": report_id,
                "case_id": case.case_id,
                "run_id": run.run_id,
                "overall": {
                    "verdict": "insufficient",
                    "risk_score": risk_score,
                    "evidence_sufficiency": "low",
                    "input_quality": (
                        "degraded"
                        if face_failed
                        or any(
                            item.score.input_quality == "degraded"
                            for item in evidence_list
                        )
                        else "acceptable"
                    ),
                    "fusion_version": "int_m2_quality_gated_rules_v2",
                },
                "dimensions": [
                    RealAnalysisRunner._claim_dimension(claim_rag, ocr=ocr),
                    {
                        "dimension": "image_forensics",
                        "status": "completed" if image_evidence else "unavailable",
                        "risk_score": image_risk_score,
                        "evidence_ids": [item.evidence_id for item in image_evidence],
                        "summary": (
                            "；".join(item.finding for item in image_evidence)
                            if image_evidence
                            else "人脸几何模块未产生可用证据"
                        ),
                        "limitations": list(
                            dict.fromkeys(
                                [
                                    *(
                                        limitation
                                        for item in image_evidence
                                        for limitation in item.limitations
                                    ),
                                    *(
                                        [
                                            "人脸几何对齐需要每张前后图恰好一张人脸；本次模块失败或不适用，不等于图像正常"
                                        ]
                                        if face_unavailable
                                        else []
                                    ),
                                ]
                            )
                        ),
                    },
                    RealAnalysisRunner._review_dimension(review),
                    RealAnalysisRunner._cross_modal_dimension(
                        cross_modal, ocr=ocr, face=face
                    ),
                ],
                "supporting_evidence_ids": [
                    item.evidence_id
                    for item in evidence_list
                    if item.evidence_id not in conflicting_evidence_ids
                ],
                "conflicting_evidence_ids": conflicting_evidence_ids,
                "missing_information": [
                    *([] if has_conclusive_claim_rag else ["宣称来源证据"]),
                    *(
                        []
                        if has_conclusive_cross_modal
                        else ["可判定的语义一致性模型结果"]
                    ),
                    *([] if review is not None else ["评论输入"]),
                    *(
                        []
                        if not face_unavailable
                        else ["可用于人脸几何核验的单人脸前后图"]
                    ),
                    *([] if not has_degraded_aigc else ["原始或无损图片"]),
                ],
                "recommendations": [
                    "结合原始拍摄条件和可核验功效材料继续复核",
                    *(
                        []
                        if not has_degraded_aigc
                        else ["优先上传原始或无损图片后重新运行 AI 生成鉴伪"]
                    ),
                ],
                "limitations": [
                    "MediaPipe 分数是未校准的几何指标，不是篡改概率",
                    *(
                        [
                            "单图未执行人脸前后几何比较；缺失该证据不能解释为低风险"
                            if face_skipped
                            else "人脸几何模块失败或不适用；缺失该证据不能解释为低风险"
                        ]
                        if face_unavailable
                        else []
                    ),
                    "OCR 只提取文字和坐标，不证明文字内容真实",
                    "CO-SPY/AIDE 原始分数未校准且证据相关，不做独立概率累加",
                    "IML-ViT 掩码响应与阈值面积未经美妆领域校准，不是篡改概率",
                    "跨模态关系结论不等于产品功效、图片真实性或因果证据",
                    "RAG 聚合结论与模型原始分数未校准为宣称真假概率",
                    *(
                        []
                        if not has_degraded_aigc
                        else [
                            "有损重新编码输入（JPEG/有损 WebP）下 AIDE/CO-SPY 证据已降级，原始分仅在图像维度保留审计，不进入总体风险聚合"
                        ]
                    ),
                ],
                "duration_ms": duration_ms,
            }
        )

    @staticmethod
    def _claim_dimension(
        claim_rag: Evidence | None, *, ocr: Evidence
    ) -> dict[str, object]:
        if claim_rag is None:
            return {
                "dimension": "claim_verification",
                "status": "insufficient",
                "risk_score": 0.0,
                "evidence_ids": [ocr.evidence_id],
                "summary": ocr.finding,
                "limitations": list(ocr.limitations),
            }
        return {
            "dimension": "claim_verification",
            "status": (
                "completed"
                if str(claim_rag.relation.status) in {"supports", "contradicts"}
                else "insufficient"
            ),
            "risk_score": claim_rag.score.risk_score,
            "evidence_ids": [claim_rag.evidence_id],
            "summary": claim_rag.finding,
            "limitations": list(claim_rag.limitations),
        }

    @staticmethod
    def _review_dimension(review: Evidence | None) -> dict[str, object]:
        if review is None:
            return {
                "dimension": "review_forensics",
                "status": "unavailable",
                "risk_score": None,
                "evidence_ids": [],
                "summary": "案例未提供评论，未执行评论真实性分析",
                "limitations": ["缺少可追溯评论原文与行为字段"],
            }
        return {
            "dimension": "review_forensics",
            "status": "completed",
            "risk_score": review.score.risk_score,
            "evidence_ids": [review.evidence_id],
            "summary": review.finding,
            "limitations": list(review.limitations),
        }

    @staticmethod
    def _cross_modal_dimension(
        cross_modal: Evidence | None, *, ocr: Evidence, face: Evidence | None
    ) -> dict[str, object]:
        if cross_modal is None:
            return {
                "dimension": "cross_modal",
                "status": "insufficient",
                "risk_score": None,
                "evidence_ids": [
                    ocr.evidence_id,
                    *([face.evidence_id] if face is not None else []),
                ],
                "summary": (
                    "OCR 与几何 Evidence 已汇入同一 Run，尚未执行语义一致性模型"
                    if face is not None
                    else "人脸几何证据不可用，未执行依赖该证据的语义一致性模型"
                ),
                "limitations": ["不能从 OCR 置信度或几何分数推出宣称真实性"],
            }
        return {
            "dimension": "cross_modal",
            "status": (
                "completed"
                if str(cross_modal.relation.status) in {"supports", "contradicts"}
                else "insufficient"
            ),
            "risk_score": cross_modal.score.risk_score,
            "evidence_ids": [cross_modal.evidence_id],
            "summary": cross_modal.finding,
            "limitations": list(cross_modal.limitations),
        }
