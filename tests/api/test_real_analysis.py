from __future__ import annotations

import hashlib
import json
import os
import subprocess
from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from services.api.app import create_app
from services.api.config import ApiSettings
from services.api.fixture_analysis import build_fixture_analysis
from services.api.real_analysis import (
    RealAnalysisError,
    RealAnalysisRunner,
    _ModuleResult,
)
from src.adapters import AdapterError
from src.schemas import Case, Evidence, Report, Run


def _create_directory_link(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=True)
        return
    except OSError as symlink_error:
        if os.name != "nt":
            pytest.skip(f"directory symlinks are unavailable: {symlink_error}")
    completed = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        pytest.skip(f"directory junctions are unavailable: {completed.stderr}")


def _remove_directory_link(link: Path) -> None:
    if link.is_symlink():
        link.unlink()
    elif link.exists():
        link.rmdir()


class FakeRealRunner:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.rollback_calls: list[tuple[str, ...]] = []
        self.finalize_calls: list[tuple[str, ...]] = []

    def analyze(
        self,
        case: Case,
        *,
        now: datetime,
    ) -> tuple[Run, tuple[Evidence, ...], Report]:
        self.calls.append(case.case_id)
        fixture_run, fixture_evidence, fixture_report = build_fixture_analysis(
            case, now=now
        )
        ocr_payload = fixture_evidence[0].model_dump(mode="json")
        ocr_payload["evidence_id"] = "EV_REAL_OCR"
        ocr_payload["dimension"] = "content_parsing"
        ocr_payload["producer"]["role"] = "traceable_text_extraction"
        ocr = Evidence.model_validate(ocr_payload)
        face_payload = fixture_evidence[0].model_dump(mode="json")
        face_payload["evidence_id"] = "EV_REAL_FACE"
        face_payload["dimension"] = "image_forensics"
        face_payload["producer"]["role"] = "geometry_alignment_baseline"
        face = Evidence.model_validate(face_payload)

        run_payload = fixture_run.model_dump(mode="json")
        run_payload["runtime_profile"] = "local_fallback"
        run_payload["modules"][0]["module_name"] = "real_models"
        run_payload["modules"][0]["model_profile"] = "real_test_double"
        run_payload["modules"][0]["is_precomputed"] = False
        run_payload["modules"][0]["output_evidence_ids"] = [
            ocr.evidence_id,
            face.evidence_id,
        ]
        run = Run.model_validate(run_payload)

        report_payload = fixture_report.model_dump(mode="json")
        report_payload["overall"]["fusion_version"] = "int_m1_real_test"
        report_payload["supporting_evidence_ids"] = [
            ocr.evidence_id,
            face.evidence_id,
        ]
        report_payload["dimensions"][1]["evidence_ids"] = [
            ocr.evidence_id,
            face.evidence_id,
        ]
        report = Report.model_validate(report_payload)
        return run, (ocr, face), report

    def rollback_artifacts(self, evidence_list: tuple[Evidence, ...]) -> None:
        self.rollback_calls.append(tuple(item.evidence_id for item in evidence_list))

    def finalize_artifacts(self, evidence_list: tuple[Evidence, ...]) -> None:
        self.finalize_calls.append(tuple(item.evidence_id for item in evidence_list))


class FailingRealRunner(FakeRealRunner):
    def analyze(
        self,
        case: Case,
        *,
        now: datetime,
    ) -> tuple[Run, tuple[Evidence, ...], Report]:
        raise RealAnalysisError("MODEL_NOT_AVAILABLE", "MediaPipe model is unavailable")


@pytest.fixture
def real_runner() -> FakeRealRunner:
    return FakeRealRunner()


@pytest_asyncio.fixture
async def real_app(
    tmp_path: Path,
    real_runner: FakeRealRunner,
) -> AsyncIterator[FastAPI]:
    settings = ApiSettings(
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'real-api.db').as_posix()}",
        runtime_profile="local_fallback",
    )
    app = create_app(settings, real_analysis_runner=real_runner)
    async with app.router.lifespan_context(app):
        yield app


@pytest.mark.asyncio
async def test_real_profile_persists_two_evidence_in_one_run(
    real_app: FastAPI,
    real_runner: FakeRealRunner,
    valid_case: Case,
) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=real_app), base_url="http://test"
    ) as client:
        assert (
            await client.post("/api/cases", json=valid_case.model_dump(mode="json"))
        ).status_code == 201
        analyzed = await client.post(f"/api/cases/{valid_case.case_id}/analyze")
        assert analyzed.status_code == 200
        run = Run.model_validate(analyzed.json())
        evidence_response = await client.get(f"/api/runs/{run.run_id}/evidence")
        report_response = await client.get(f"/api/runs/{run.run_id}/report")

    evidence_list = [Evidence.model_validate(item) for item in evidence_response.json()]
    report = Report.model_validate(report_response.json())
    assert real_runner.calls == [valid_case.case_id]
    assert run.runtime_profile == "local_fallback"
    assert {item.evidence_id for item in evidence_list} == {
        "EV_REAL_OCR",
        "EV_REAL_FACE",
    }
    assert {item.run_id for item in evidence_list} == {run.run_id}
    assert set(report.supporting_evidence_ids) == {"EV_REAL_OCR", "EV_REAL_FACE"}
    assert real_runner.finalize_calls == [("EV_REAL_OCR", "EV_REAL_FACE")]


@pytest.mark.asyncio
async def test_real_profile_returns_stable_dependency_failure(
    tmp_path: Path,
    valid_case: Case,
) -> None:
    settings = ApiSettings(
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'failed-api.db').as_posix()}",
        runtime_profile="local_fallback",
    )
    app = create_app(settings, real_analysis_runner=FailingRealRunner())
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        await client.post("/api/cases", json=valid_case.model_dump(mode="json"))
        response = await client.post(f"/api/cases/{valid_case.case_id}/analyze")

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "MODEL_NOT_AVAILABLE",
            "message": "MediaPipe model is unavailable",
        }
    }


@pytest.mark.asyncio
async def test_analysis_conflict_requests_artifact_rollback(
    real_app: FastAPI,
    real_runner: FakeRealRunner,
    valid_case: Case,
) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=real_app), base_url="http://test"
    ) as client:
        await client.post("/api/cases", json=valid_case.model_dump(mode="json"))
        first = await client.post(f"/api/cases/{valid_case.case_id}/analyze")
        second = await client.post(f"/api/cases/{valid_case.case_id}/analyze")

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "ANALYSIS_CONFLICT"
    assert real_runner.rollback_calls == [("EV_REAL_OCR", "EV_REAL_FACE")]
    assert real_runner.finalize_calls == [("EV_REAL_OCR", "EV_REAL_FACE")]


@pytest.mark.parametrize("unsafe_case_id", [r"..\..", "../..", r"C:\outside"])
def test_real_runner_rejects_unsafe_case_id_before_starting_modules(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    valid_case: Case,
    unsafe_case_id: str,
) -> None:
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            data_root=tmp_path / "data",
            artifact_root=tmp_path / "runtime",
        )
    )
    unsafe_case = valid_case.model_copy(update={"case_id": unsafe_case_id})
    module_called = False

    def unexpected_module(*args: object, **kwargs: object) -> None:
        nonlocal module_called
        module_called = True

    monkeypatch.setattr(runner, "_run_module", unexpected_module)

    with pytest.raises(RealAnalysisError) as captured:
        runner.analyze(
            unsafe_case,
            now=datetime.fromisoformat("2026-08-08T14:00:00+08:00"),
        )

    assert captured.value.code == "INPUT_VALIDATION_FAILED"
    assert not module_called


def test_real_runner_rejects_case_directory_symlink_escape(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    valid_case: Case,
) -> None:
    data_root = tmp_path / "data"
    data_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    case_link = data_root / valid_case.case_id
    _create_directory_link(case_link, outside)
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            data_root=data_root,
            artifact_root=tmp_path / "runtime",
        )
    )
    module_called = False

    def unexpected_module(*args: object, **kwargs: object) -> None:
        nonlocal module_called
        module_called = True

    monkeypatch.setattr(runner, "_run_module", unexpected_module)

    try:
        with pytest.raises(RealAnalysisError) as captured:
            runner.analyze(
                valid_case,
                now=datetime.fromisoformat("2026-08-08T14:00:00+08:00"),
            )

        assert captured.value.code == "INPUT_VALIDATION_FAILED"
        assert not module_called
    finally:
        _remove_directory_link(case_link)


def test_rollback_only_removes_pending_transaction_directories(
    tmp_path: Path,
    valid_case: Case,
) -> None:
    artifact_root = tmp_path / "runtime"
    runner = RealAnalysisRunner(
        ApiSettings(runtime_profile="local_fallback", artifact_root=artifact_root)
    )
    _, evidence_list, _ = build_fixture_analysis(
        valid_case,
        now=datetime.fromisoformat("2026-08-08T14:00:00+08:00"),
    )
    evidence = evidence_list[0]
    directory = artifact_root / "artifacts" / evidence.case_id / evidence.evidence_id
    directory.mkdir(parents=True)
    marker = directory / "keep.txt"
    marker.write_text("existing successful artifact", encoding="utf-8")

    runner.rollback_artifacts(evidence_list)
    assert marker.is_file()

    runner._register_pending_rollback(evidence_list, (directory,))
    runner.rollback_artifacts(evidence_list)
    assert not directory.exists()

    directory.mkdir(parents=True)
    marker.write_text("must survive a repeated rollback", encoding="utf-8")
    runner.rollback_artifacts(evidence_list)
    assert marker.is_file()

    runner._register_pending_rollback(evidence_list, (directory,))
    runner.finalize_artifacts(evidence_list)
    runner.rollback_artifacts(evidence_list)
    assert marker.is_file()


def test_rollback_rejects_directory_link_to_existing_artifacts(
    tmp_path: Path,
    valid_case: Case,
) -> None:
    artifact_root = tmp_path / "runtime"
    runner = RealAnalysisRunner(
        ApiSettings(runtime_profile="local_fallback", artifact_root=artifact_root)
    )
    _, evidence_list, _ = build_fixture_analysis(
        valid_case,
        now=datetime.fromisoformat("2026-08-08T14:00:00+08:00"),
    )
    namespace = artifact_root / "artifacts" / valid_case.case_id
    successful = namespace / "existing_success"
    successful.mkdir(parents=True)
    marker = successful / "keep.txt"
    marker.write_text("successful run must survive", encoding="utf-8")
    pending_link = namespace / "pending_transaction"
    _create_directory_link(pending_link, successful)

    try:
        runner._register_pending_rollback(evidence_list, (pending_link,))
        runner.rollback_artifacts(evidence_list)

        assert marker.is_file()
        assert pending_link.exists()
    finally:
        _remove_directory_link(pending_link)


def _fixed_analysis_ids() -> list[SimpleNamespace]:
    return [SimpleNamespace(hex=str(index) * 32) for index in range(1, 5)]


def _fixed_artifact_directories(
    artifact_root: Path,
    case_id: str,
) -> tuple[Path, Path]:
    namespace = artifact_root / "artifacts" / case_id
    return (
        namespace / f"EV_OCR_{'3' * 32}",
        namespace / f"EV_FACE_{'4' * 32}",
    )


def test_analysis_failure_preserves_preexisting_artifact_directories(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    valid_case: Case,
) -> None:
    artifact_root = tmp_path / "runtime"
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            data_root=Path("data/cases"),
            artifact_root=artifact_root,
        )
    )
    directories = _fixed_artifact_directories(artifact_root, valid_case.case_id)
    expected = (b"existing committed OCR", b"existing committed face")
    markers = []
    for directory, content in zip(directories, expected, strict=True):
        directory.mkdir(parents=True)
        marker = directory / "committed.txt"
        marker.write_bytes(content)
        markers.append(marker)

    monkeypatch.setattr(runner, "_validate_runtime", lambda unused: None)
    monkeypatch.setattr(
        runner,
        "_run_module",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            RealAnalysisError("PROBE_FAILURE", "failed before publishing")
        ),
    )
    generated = iter(_fixed_analysis_ids())

    with (
        patch("services.api.real_analysis.uuid4", side_effect=lambda: next(generated)),
        pytest.raises(RealAnalysisError, match="PROBE_FAILURE"),
    ):
        runner.analyze(
            valid_case,
            now=datetime.fromisoformat("2026-08-08T15:20:00+08:00"),
        )

    assert tuple(marker.read_bytes() for marker in markers) == expected


def test_second_module_artifact_exists_only_cleans_first_module_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    valid_case: Case,
) -> None:
    artifact_root = tmp_path / "runtime"
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            data_root=Path("data/cases"),
            artifact_root=artifact_root,
        )
    )
    ocr_directory, face_directory = _fixed_artifact_directories(
        artifact_root, valid_case.case_id
    )
    face_directory.mkdir(parents=True)
    face_marker = face_directory / "committed.txt"
    face_marker.write_bytes(b"existing committed face")

    monkeypatch.setattr(runner, "_validate_runtime", lambda unused: None)

    def run_module(failure_code: str, *args: object, **kwargs: object) -> object:
        if failure_code == "OCR_RUNNER_FAILED":
            ocr_directory.mkdir(parents=True)
            (ocr_directory / "new.txt").write_bytes(b"new OCR transaction")
            return object()
        raise AdapterError("ARTIFACT_EXISTS", "face artifacts already exist")

    monkeypatch.setattr(runner, "_run_module", run_module)
    generated = iter(_fixed_analysis_ids())

    with (
        patch("services.api.real_analysis.uuid4", side_effect=lambda: next(generated)),
        pytest.raises(RealAnalysisError) as captured,
    ):
        runner.analyze(
            valid_case,
            now=datetime.fromisoformat("2026-08-08T15:30:00+08:00"),
        )

    assert captured.value.code == "ARTIFACT_EXISTS"
    assert not ocr_directory.exists()
    assert face_marker.read_bytes() == b"existing committed face"


def test_artifact_claim_conflict_does_not_start_module_or_clean_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    valid_case: Case,
) -> None:
    artifact_root = tmp_path / "runtime"
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            data_root=Path("data/cases"),
            artifact_root=artifact_root,
        )
    )
    ocr_directory, _ = _fixed_artifact_directories(artifact_root, valid_case.case_id)
    ocr_directory.parent.mkdir(parents=True)
    claim = ocr_directory.with_name(f".{ocr_directory.name}.claim")
    claim.mkdir()
    module_called = False

    monkeypatch.setattr(runner, "_validate_runtime", lambda unused: None)

    def unexpected_module(*args: object, **kwargs: object) -> None:
        nonlocal module_called
        module_called = True

    monkeypatch.setattr(runner, "_run_module", unexpected_module)
    generated = iter(_fixed_analysis_ids())

    with (
        patch("services.api.real_analysis.uuid4", side_effect=lambda: next(generated)),
        pytest.raises(RealAnalysisError) as captured,
    ):
        runner.analyze(
            valid_case,
            now=datetime.fromisoformat("2026-08-08T15:40:00+08:00"),
        )

    assert captured.value.code == "ARTIFACT_EXISTS"
    assert not module_called
    assert claim.is_dir()
    assert not ocr_directory.exists()


def test_xmodal_runtime_requires_interpreter_and_both_model_snapshots(
    tmp_path: Path,
) -> None:
    case_root = tmp_path / "case"
    detection = tmp_path / "ocr_det"
    recognition = tmp_path / "ocr_rec"
    siglip = tmp_path / "siglip"
    qwen = tmp_path / "qwen"
    for directory in (case_root, detection, recognition, siglip, qwen):
        directory.mkdir()
    ocr_python = tmp_path / "ocr_python.exe"
    mediapipe_python = tmp_path / "mediapipe_python.exe"
    mediapipe_task = tmp_path / "face.task"
    xmodal_python = tmp_path / "xmodal_python.exe"
    for path in (ocr_python, mediapipe_python, mediapipe_task, xmodal_python):
        path.write_bytes(b"fixture")
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            ocr_python=ocr_python,
            mediapipe_python=mediapipe_python,
            mediapipe_task_model=mediapipe_task,
            ocr_detection_model_dir=detection,
            ocr_recognition_model_dir=recognition,
            xmodal_enabled=True,
            xmodal_python=xmodal_python,
            xmodal_siglip_model=siglip,
            xmodal_qwen_model=qwen,
        )
    )

    runner._validate_runtime(case_root)
    qwen.rmdir()
    with pytest.raises(RealAnalysisError) as captured:
        runner._validate_runtime(case_root)

    assert captured.value.code == "INPUT_VALIDATION_FAILED"
    assert "qwen" in captured.value.message


def test_claim_rag_runtime_requires_interpreter_kb_and_three_model_snapshots(
    tmp_path: Path,
) -> None:
    directories = {
        name: tmp_path / name
        for name in ("case", "ocr_det", "ocr_rec", "kb", "bge-m3", "reranker", "qwen")
    }
    for directory in directories.values():
        directory.mkdir()
    files = {
        name: tmp_path / name
        for name in ("ocr.exe", "mediapipe.exe", "face.task", "rag.exe")
    }
    for path in files.values():
        path.write_bytes(b"fixture")
    model_root = tmp_path / "models"
    model_root.mkdir()
    directories["bge-m3"].replace(model_root / "bge-m3")
    directories["reranker"].replace(model_root / "bge-reranker-v2-m3")
    directories["qwen"].replace(model_root / "qwen3.5-4b")
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            ocr_python=files["ocr.exe"],
            mediapipe_python=files["mediapipe.exe"],
            mediapipe_task_model=files["face.task"],
            ocr_detection_model_dir=directories["ocr_det"],
            ocr_recognition_model_dir=directories["ocr_rec"],
            rag_enabled=True,
            rag_python=files["rag.exe"],
            rag_kb_root=directories["kb"],
            rag_model_root=model_root,
        )
    )

    runner._validate_runtime(directories["case"])
    (model_root / "qwen3.5-4b").rmdir()
    with pytest.raises(RealAnalysisError) as captured:
        runner._validate_runtime(directories["case"])

    assert captured.value.code == "INPUT_VALIDATION_FAILED"
    assert "qwen3.5-4b" in captured.value.message


def test_iml_vit_runtime_requires_interpreter_source_and_checkpoint(
    tmp_path: Path,
) -> None:
    case_root = tmp_path / "case"
    detection = tmp_path / "ocr_det"
    recognition = tmp_path / "ocr_rec"
    source = tmp_path / "iml_source"
    for directory in (case_root, detection, recognition, source):
        directory.mkdir()
    ocr_python = tmp_path / "ocr.exe"
    mediapipe_python = tmp_path / "mediapipe.exe"
    mediapipe_task = tmp_path / "face.task"
    iml_python = tmp_path / "iml.exe"
    checkpoint = tmp_path / "iml.pth"
    for path in (
        ocr_python,
        mediapipe_python,
        mediapipe_task,
        iml_python,
        checkpoint,
    ):
        path.write_bytes(b"fixture")
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            ocr_python=ocr_python,
            mediapipe_python=mediapipe_python,
            mediapipe_task_model=mediapipe_task,
            ocr_detection_model_dir=detection,
            ocr_recognition_model_dir=recognition,
            iml_vit_enabled=True,
            iml_vit_python=iml_python,
            iml_vit_source_root=source,
            iml_vit_checkpoint=checkpoint,
        )
    )

    runner._validate_runtime(case_root)
    checkpoint.unlink()
    with pytest.raises(RealAnalysisError) as captured:
        runner._validate_runtime(case_root)

    assert captured.value.code == "MODEL_NOT_AVAILABLE"
    assert "iml.pth" in captured.value.message


def test_rag_and_xmodal_run_in_order_and_xmodal_receives_all_snapshot_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    valid_case: Case,
) -> None:
    data_root = tmp_path / "data"
    (data_root / valid_case.case_id).mkdir(parents=True)
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            data_root=data_root,
            artifact_root=tmp_path / "runtime",
            iml_vit_enabled=True,
            rag_enabled=True,
            xmodal_enabled=True,
        )
    )
    now = datetime.fromisoformat("2026-09-11T21:00:00+08:00")
    captured_xmodal_command: list[str] = []
    calls: list[str] = []

    monkeypatch.setattr(runner, "_validate_runtime", lambda unused: None)
    monkeypatch.setattr(runner, "_rag_fallback_used", lambda evidence, root: False)

    def fake_run_module(
        failure_code: str, command: list[str], output_path: Path
    ) -> _ModuleResult:
        calls.append(failure_code)
        if failure_code == "XMODAL_RUNNER_FAILED":
            captured_xmodal_command.extend(command)
            raise RealAnalysisError("EXPECTED_STOP", "command captured")
        run_path = Path(command[command.index("--run") + 1])
        active_run = Run.model_validate_json(run_path.read_text(encoding="utf-8"))
        _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
        payload = base_evidence[0].model_dump(mode="json")
        payload["run_id"] = active_run.run_id
        payload["evidence_id"] = command[command.index("--evidence-id") + 1]
        if failure_code == "OCR_RUNNER_FAILED":
            payload["dimension"] = "content_parsing"
            payload["producer"]["method"] = "ppocr_v6"
        elif failure_code == "CLAIM_RAG_RUNNER_FAILED":
            payload["dimension"] = "claim_verification"
            payload["producer"]["method"] = "bge_m3_reranker_qwen_claim_rag_v1"
        elif failure_code == "IML_VIT_RUNNER_FAILED":
            payload["dimension"] = "image_forensics"
            payload["producer"]["method"] = "iml_vit_localization_v1"
        else:
            payload["dimension"] = "image_forensics"
            payload["producer"]["method"] = "mediapipe_alignment_v1"
        evidence = Evidence.model_validate(payload)
        output_path.write_text(evidence.model_dump_json(), encoding="utf-8")
        return _ModuleResult(evidence, now, now, 0)

    monkeypatch.setattr(runner, "_run_module", fake_run_module)
    generated = iter([SimpleNamespace(hex=str(index) * 32) for index in range(1, 8)])

    with (
        patch("services.api.real_analysis.uuid4", side_effect=lambda: next(generated)),
        pytest.raises(RealAnalysisError) as captured,
    ):
        runner.analyze(valid_case, now=now)

    assert captured.value.code == "EXPECTED_STOP"
    assert calls == [
        "OCR_RUNNER_FAILED",
        "MEDIAPIPE_RUNNER_FAILED",
        "IML_VIT_RUNNER_FAILED",
        "CLAIM_RAG_RUNNER_FAILED",
        "XMODAL_RUNNER_FAILED",
    ]
    upstream_paths = [
        Path(captured_xmodal_command[index + 1]).name
        for index, value in enumerate(captured_xmodal_command)
        if value == "--upstream-evidence"
    ]
    assert upstream_paths == [
        "evidence_ocr.json",
        "evidence_face.json",
        "evidence_iml_vit.json",
        "evidence_rag.json",
    ]


@pytest.mark.parametrize(
    "failure_code", ["FACE_COUNT_UNSUPPORTED", "MEDIAPIPE_RUNNER_FAILED"]
)
def test_face_failure_keeps_ocr_evidence_and_partial_report(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    valid_case: Case,
    failure_code: str,
) -> None:
    case_root = tmp_path / "data" / valid_case.case_id
    case_root.mkdir(parents=True)
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            data_root=tmp_path / "data",
            artifact_root=tmp_path / "runtime",
            xmodal_enabled=True,
        )
    )
    now = datetime.now().astimezone()
    monkeypatch.setattr(runner, "_validate_runtime", lambda unused: None)

    def fake_run_module(
        code: str, command: list[str], output_path: Path
    ) -> _ModuleResult:
        if code == "MEDIAPIPE_RUNNER_FAILED":
            raise RealAnalysisError(failure_code, "face count unsupported")
        if code != "OCR_RUNNER_FAILED":
            pytest.fail(f"unexpected model call: {code}")
        active_run = Run.model_validate_json(
            Path(command[command.index("--run") + 1]).read_text(encoding="utf-8")
        )
        _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
        payload = base_evidence[0].model_dump(mode="json")
        payload["run_id"] = active_run.run_id
        payload["evidence_id"] = command[command.index("--evidence-id") + 1]
        payload["dimension"] = "content_parsing"
        payload["producer"]["method"] = "ppocr_v6"
        evidence = Evidence.model_validate(payload)
        output_path.write_text(evidence.model_dump_json(), encoding="utf-8")
        return _ModuleResult(evidence, now, now, 0)

    monkeypatch.setattr(runner, "_run_module", fake_run_module)
    run, evidence_list, report = runner.analyze(valid_case, now=now)

    assert run.status.value == "partial_failed"
    assert [module.status.value for module in run.modules] == [
        "completed",
        "failed",
        "skipped",
    ]
    assert run.modules[1].failure_code == failure_code
    assert run.modules[1].output_evidence_ids == ()
    assert run.modules[2].failure_code == "UPSTREAM_FACE_UNAVAILABLE"
    assert len(evidence_list) == 1
    assert report.overall.verdict.value == "insufficient"
    assert report.dimensions[1].status.value == "unavailable"
    assert report.dimensions[1].risk_score is None
    assert "可用于人脸几何核验的单人脸前后图" in report.missing_information
    assert any("不等于图像正常" in text for text in report.dimensions[1].limitations)


@pytest.mark.parametrize(
    "child_code", ["FACE_COUNT_UNSUPPORTED", "INPUT_HASH_MISMATCH"]
)
def test_face_runner_structured_failure_preserves_adapter_code(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    child_code: str,
) -> None:
    runner = RealAnalysisRunner(ApiSettings(runtime_profile="local_fallback"))
    failure_path = tmp_path / "face_failure.json"

    def fake_subprocess(*args: object, **kwargs: object) -> SimpleNamespace:
        failure_path.write_text('{"code":"' + child_code + '"}', encoding="utf-8")
        return SimpleNamespace(returncode=2)

    monkeypatch.setattr(subprocess, "run", fake_subprocess)
    with pytest.raises(RealAnalysisError) as captured:
        runner._run_module(
            "MEDIAPIPE_RUNNER_FAILED",
            ["python", "face.py", "--failure-output", str(failure_path)],
            tmp_path / "face_evidence.json",
        )
    assert captured.value.code == child_code


@pytest.mark.parametrize("role", ["image", "after"])
@pytest.mark.parametrize("attempts", [1, 2])
def test_single_image_skips_only_face_and_runs_xmodal_with_iml(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    valid_case: Case,
    role: str,
    attempts: int,
) -> None:
    value = valid_case.model_dump(mode="json")
    value["post"]["images"] = [value["post"]["images"][-1]]
    value["post"]["images"][0]["role"] = role
    case = Case.model_validate(value)
    (tmp_path / "data" / case.case_id).mkdir(parents=True)
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            data_root=tmp_path / "data",
            artifact_root=tmp_path / "runtime",
            iml_vit_enabled=True,
            xmodal_enabled=True,
        )
    )
    now = datetime.now().astimezone()
    runtime_options: dict[str, bool] = {}
    calls: list[str] = []

    def runtime(root: Path, **options: bool) -> None:
        runtime_options.update(options)

    monkeypatch.setattr(runner, "_validate_runtime", runtime)

    def fake_module(code: str, command: list[str], output: Path) -> _ModuleResult:
        calls.append(code)
        assert code in {
            "OCR_RUNNER_FAILED",
            "IML_VIT_RUNNER_FAILED",
            "XMODAL_RUNNER_FAILED",
        }
        if code == "XMODAL_RUNNER_FAILED":
            upstream = [
                Path(command[i + 1]).name
                for i, arg in enumerate(command)
                if arg == "--upstream-evidence"
            ]
            assert upstream == ["evidence_ocr.json", "evidence_iml_vit.json"]
        assert (
            command[command.index("--target-image-id") + 1]
            == case.post.images[0].image_id
        )
        active = Run.model_validate_json(
            Path(command[command.index("--run") + 1]).read_text(encoding="utf-8")
        )
        _, base, _ = build_fixture_analysis(case, now=now)
        data = base[0].model_dump(mode="json")
        data["run_id"] = active.run_id
        data["evidence_id"] = command[command.index("--evidence-id") + 1]
        data["dimension"] = {
            "OCR_RUNNER_FAILED": "content_parsing",
            "IML_VIT_RUNNER_FAILED": "image_forensics",
            "XMODAL_RUNNER_FAILED": "cross_modal",
        }[code]
        data["producer"]["method"] = {
            "OCR_RUNNER_FAILED": "ppocr_v6",
            "IML_VIT_RUNNER_FAILED": "iml_vit_localization_v1",
            "XMODAL_RUNNER_FAILED": "siglip2_qwen_cross_modal_v1",
        }[code]
        if code == "XMODAL_RUNNER_FAILED":
            # Synthetic child output still goes through the real hash/fallback gate.
            relative = f"artifacts/{case.case_id}/{data['evidence_id']}/raw.json"
            raw = json.dumps(
                {"review": {"fallback_used": False, "attempts": attempts}}
            ).encode()
            artifact = runner._settings.artifact_root / relative
            artifact.parent.mkdir(parents=True, exist_ok=True)
            artifact.write_bytes(raw)
            data["provenance"]["artifacts"] = [
                {
                    "artifact_id": "art_cross_modal_raw",
                    "kind": "raw_output",
                    "path": relative,
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "media_type": "application/json",
                }
            ]
        evidence = Evidence.model_validate(data)
        output.write_text(evidence.model_dump_json(), encoding="utf-8")
        return _ModuleResult(evidence, now, now, 0)

    monkeypatch.setattr(runner, "_run_module", fake_module)
    run, evidence, report = runner.analyze(case, now=now)
    assert calls == [
        "OCR_RUNNER_FAILED",
        "IML_VIT_RUNNER_FAILED",
        "XMODAL_RUNNER_FAILED",
    ]
    assert runtime_options == {"require_review": False, "require_face": False}
    assert run.status.value == "completed"
    face = next(
        module for module in run.modules if module.module_name == "mediapipe_face"
    )
    assert face.status.value == "skipped"
    assert face.failure_code == "FACE_PAIR_NOT_APPLICABLE"
    assert face.output_evidence_ids == () and face.started_at is None
    assert run.modules[-1].status.value == "completed"
    assert run.modules[-1].failure_code is None
    assert run.modules[-1].retry_count == attempts - 1
    assert len(evidence) == 3
    assert report.overall.input_quality.value == "acceptable"
    assert any("单图未执行" in item for item in report.limitations)


def test_single_image_runtime_requires_xmodal_but_not_face_weights(
    tmp_path: Path,
) -> None:
    python = tmp_path / "python.exe"
    python.write_bytes(b"test stub")
    case_root = tmp_path / "case"
    case_root.mkdir()
    runner = RealAnalysisRunner(
        ApiSettings(
            ocr_python=python,
            ocr_detection_model_dir=case_root,
            ocr_recognition_model_dir=case_root,
            xmodal_enabled=True,
            mediapipe_python=tmp_path / "absent-python",
            mediapipe_task_model=tmp_path / "absent-task",
            xmodal_python=tmp_path / "absent-xmodal",
        )
    )
    with pytest.raises(RealAnalysisError, match="MODEL_NOT_AVAILABLE"):
        runner._validate_runtime(case_root, require_face=False)
    runner = RealAnalysisRunner(
        runner._settings.model_copy(
            update={
                "xmodal_python": python,
                "xmodal_siglip_model": case_root,
                "xmodal_qwen_model": case_root,
            }
        )
    )
    runner._validate_runtime(case_root, require_face=False)
    with pytest.raises(RealAnalysisError):
        runner._validate_runtime(case_root)
