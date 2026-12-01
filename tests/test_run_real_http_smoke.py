from __future__ import annotations

import json
from pathlib import Path

import pytest
from httpx import AsyncClient, MockTransport, Request, Response

from scripts.run_real_http_smoke import (
    _ensure_case,
    _preflight,
    load_settings,
    main_async,
    validate_env_file_safety,
)
from services.api.config import ApiSettings
from src.schemas import Case

PROJECT_ROOT = Path(__file__).parents[1]


def _case() -> Case:
    return Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "case_001",
            "source_type": "fixture",
            "post": {
                "content": "测试内容",
                "images": [
                    {
                        "image_id": "img_001",
                        "path": "images/test.png",
                        "role": "after",
                        "sha256": "a" * 64,
                    }
                ],
            },
            "comments": [],
            "metadata": {
                "platform": "synthetic",
                "product_name": None,
                "ingested_at": "2026-09-11T00:00:00Z",
            },
        }
    )


def test_env_file_loads_local_fallback_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TRUSTLENS_RUNTIME_PROFILE", raising=False)
    env_file = tmp_path / "demo.env"
    env_file.write_text("TRUSTLENS_RUNTIME_PROFILE=local_fallback\n", encoding="utf-8")

    settings = load_settings(env_file)

    assert isinstance(settings, ApiSettings)
    assert settings.runtime_profile == "local_fallback"


def test_demo_env_safety_rejects_sensitive_key_without_echoing_value(
    tmp_path: Path,
) -> None:
    env_file = tmp_path / "unsafe.env"
    env_file.write_text(
        "TRUSTLENS_RUNTIME_PROFILE=local_fallback\n"
        "TRUSTLENS_API_TOKEN=do-not-echo-this-value\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="DEMO_ENV_SAFETY_FAILED") as error:
        validate_env_file_safety(env_file)

    assert "TRUSTLENS_API_TOKEN" in str(error.value)
    assert "do-not-echo-this-value" not in str(error.value)


def test_demo_env_safety_rejects_database_url_credentials(tmp_path: Path) -> None:
    env_file = tmp_path / "unsafe-db.env"
    env_file.write_text(
        "TRUSTLENS_DATABASE_URL=postgresql://demo:do-not-echo@localhost/trustlens\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="credentials in TRUSTLENS_DATABASE_URL") as error:
        validate_env_file_safety(env_file)

    assert "do-not-echo" not in str(error.value)


def test_demo_env_safety_accepts_committed_example() -> None:
    validate_env_file_safety(PROJECT_ROOT / "configs" / "int_m2_full.example.env")


@pytest.mark.asyncio
async def test_cli_rejects_sensitive_env_before_loading_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case_path = tmp_path / "case.json"
    case_path.write_text("{}", encoding="utf-8")
    env_file = tmp_path / "unsafe.env"
    env_file.write_text("DEMO_PASSWORD=do-not-echo\n", encoding="utf-8")
    monkeypatch.setattr(
        "scripts.run_real_http_smoke.load_settings",
        lambda _env_file: pytest.fail("unsafe settings must not be loaded"),
    )

    with pytest.raises(ValueError, match="DEMO_ENV_SAFETY_FAILED") as error:
        await main_async(
            [
                "--case",
                str(case_path),
                "--env-file",
                str(env_file),
                "--preflight-only",
            ]
        )

    assert "do-not-echo" not in str(error.value)


def test_preflight_reports_all_missing_enabled_paths(tmp_path: Path) -> None:
    case = _case()
    settings = ApiSettings(
        runtime_profile="local_fallback",
        data_root=tmp_path / "cases",
        artifact_root=tmp_path / "artifacts",
        ocr_python=tmp_path / "missing-python.exe",
        ocr_detection_model_dir=tmp_path / "missing-det",
        ocr_recognition_model_dir=tmp_path / "missing-rec",
        mediapipe_python=tmp_path / "missing-mediapipe.exe",
        mediapipe_task_model=tmp_path / "missing.task",
        iml_vit_enabled=True,
        iml_vit_python=tmp_path / "missing-iml.exe",
        iml_vit_source_root=tmp_path / "missing-iml-source",
        iml_vit_checkpoint=tmp_path / "missing-iml.pth",
    )

    with pytest.raises(ValueError, match="DEMO_PREFLIGHT_FAILED") as error:
        _preflight(tmp_path / "wrong-case.json", case, settings)

    assert "case path must equal" in str(error.value)
    assert "OCR Python file is missing" in str(error.value)
    assert "IML-ViT checkpoint file is missing" in str(error.value)
    assert not settings.artifact_root.exists()


@pytest.mark.asyncio
async def test_preflight_only_validates_without_starting_analysis(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    case = _case()
    data_root = tmp_path / "cases"
    case_path = data_root / case.case_id / "case.json"
    case_path.parent.mkdir(parents=True)
    case_path.write_text(case.model_dump_json(), encoding="utf-8")

    ocr_python = tmp_path / "ocr-python.exe"
    ocr_python.touch()
    ocr_detection = tmp_path / "ocr-detection"
    ocr_detection.mkdir()
    ocr_recognition = tmp_path / "ocr-recognition"
    ocr_recognition.mkdir()
    mediapipe_python = tmp_path / "mediapipe-python.exe"
    mediapipe_python.touch()
    mediapipe_model = tmp_path / "face-landmarker.task"
    mediapipe_model.touch()
    settings = ApiSettings(
        runtime_profile="local_fallback",
        data_root=data_root,
        artifact_root=tmp_path / "artifacts",
        ocr_python=ocr_python,
        ocr_detection_model_dir=ocr_detection,
        ocr_recognition_model_dir=ocr_recognition,
        mediapipe_python=mediapipe_python,
        mediapipe_task_model=mediapipe_model,
    )
    monkeypatch.setattr(
        "scripts.run_real_http_smoke.load_settings", lambda _env_file: settings
    )
    monkeypatch.setattr(
        "src.adapters.ppocr.verify_ocr_model_snapshot",
        lambda _detection, _recognition: "paddleocr==test:lock=abc:files=2",
    )

    result = await main_async(["--case", str(case_path), "--preflight-only"])

    assert result == 0
    assert capsys.readouterr().out.splitlines() == [
        "DEMO_PREFLIGHT_PASSED",
        "OCR_REVISION=paddleocr==test:lock=abc:files=2",
    ]
    assert settings.artifact_root.is_dir()


@pytest.mark.asyncio
async def test_output_is_required_for_a_real_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    case_path = tmp_path / "case.json"
    case_path.write_text("{}", encoding="utf-8")

    with pytest.raises(SystemExit) as error:
        await main_async(["--case", str(case_path)])

    assert error.value.code == 2
    assert "--output is required unless --preflight-only is used" in capsys.readouterr().err


@pytest.mark.asyncio
async def test_existing_identical_case_is_reused() -> None:
    case = _case()

    def handler(request: Request) -> Response:
        if request.method == "POST":
            return Response(409, json={"detail": "already exists"})
        return Response(200, json=case.model_dump(mode="json"))

    async with AsyncClient(
        transport=MockTransport(handler), base_url="http://test"
    ) as client:
        await _ensure_case(client, case)


@pytest.mark.asyncio
async def test_existing_different_case_is_rejected() -> None:
    case = _case()
    conflicting = case.model_dump(mode="json")
    conflicting["post"]["content"] = "不同内容"

    def handler(request: Request) -> Response:
        if request.method == "POST":
            return Response(409, json={"detail": "already exists"})
        return Response(200, content=json.dumps(conflicting).encode("utf-8"))

    async with AsyncClient(
        transport=MockTransport(handler), base_url="http://test"
    ) as client:
        with pytest.raises(RuntimeError, match="HTTP_SMOKE_CASE_CONFLICT"):
            await _ensure_case(client, case)
