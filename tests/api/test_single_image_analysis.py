"""In-process HTTP + real adapter serialization; synthetic outputs, no models/GPU."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image

from services.api.app import create_app
from services.api.config import ApiSettings
from services.api.real_analysis import (
    RealAnalysisError,
    RealAnalysisRunner,
    _ModuleResult,
)
from src.adapters.base import AdapterRunContext
from src.adapters.ppocr import OCRResult, PPOCRAdapter
from src.adapters.xmodal import (
    CrossModalAdapter,
    CrossModalDecision,
    ImageSimilarity,
    ReviewResult,
    SimilarityResult,
)
from src.schemas import Case, Evidence, Run


class EmptyOCR:
    model_revision = "synthetic-no-model"

    def analyze(self, image):
        return OCRResult((), discarded_blank_lines=1)


class Similarity:
    model_revision = "synthetic-no-model"
    model_name = "Synthetic similarity"

    def analyze(self, text, images):
        return SimilarityResult(
            tuple(ImageSimilarity(i.image_id, i.role, 0.0) for i, _ in images), ()
        )

    def close(self):
        pass


class Reviewer:
    model_revision = "synthetic-no-model"
    model_name = "Synthetic reviewer"

    def review(self, *, images, upstream_evidence, **kwargs):
        assert len(upstream_evidence) == 1
        assert upstream_evidence[0].dimension == "content_parsing"
        decision = CrossModalDecision(
            status="unknown",
            summary="Synthetic interface result",
            findings=[
                {
                    "status": "unknown",
                    "summary": "No model inference",
                    "image_ids": [i.image_id for i, _ in images],
                    "evidence_ids": [],
                }
            ],
            limitations=["Synthetic; not measured model output"],
        )
        return ReviewResult(decision, decision.model_dump_json(), 1)

    def close(self):
        pass


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["image", "after"])
@pytest.mark.parametrize(
    ("candidate_enabled", "analysis_limit"), [(False, 1), (True, 1), (True, 2)]
)
@pytest.mark.parametrize("reviewer_fails", [False, True])
async def test_single_image_http_persists_explicit_skip_and_remaining_evidence(
    tmp_path,
    monkeypatch,
    valid_case,
    role,
    candidate_enabled,
    analysis_limit,
    reviewer_fails,
):
    if reviewer_fails:

        def failed_review(self, **kwargs):
            raise RuntimeError("synthetic inference failure")

        monkeypatch.setattr(Reviewer, "review", failed_review)
    root = tmp_path / "data"
    case_root = root / valid_case.case_id
    image = tmp_path / "single.png"
    Image.new("RGB", (16, 16), "white").save(image)
    data = valid_case.model_dump(mode="json")
    data["post"]["images"] = [
        {
            "image_id": "img_02",
            "role": role,
            "path": "single.png",
            "sha256": hashlib.sha256(image.read_bytes()).hexdigest(),
        }
    ]
    case = Case.model_validate(data)
    manifest = tmp_path / "candidate.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": "qwen9b_epoch1_product_candidate_v1",
                "runtime_root": str(tmp_path / "candidate-runtime"),
                "prompt_version": "epoch1-r2",
                "max_new_tokens": 512,
                "max_attempts": 1,
                "deployment_status": "candidate_not_default",
            }
        ),
        encoding="utf-8",
    )
    settings = ApiSettings(
        runtime_profile="local_fallback",
        data_root=root,
        artifact_root=tmp_path / "artifacts",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'api.db'}",
        xmodal_enabled=True,
        xmodal_candidate_manifest=manifest if candidate_enabled else None,
        xmodal_candidate_analysis_limit=analysis_limit,
    )
    runner = RealAnalysisRunner(settings)
    validations, calls = [], []

    def validate(path, **kwargs):
        validations.append(kwargs)

    monkeypatch.setattr(runner, "_validate_runtime", validate)

    def run_module(code, command, output):
        calls.append(code)
        active = Run.model_validate_json(
            Path(command[command.index("--run") + 1]).read_bytes()
        )
        now = datetime.now(timezone.utc)
        context = AdapterRunContext(
            active,
            case_root,
            settings.artifact_root,
            command[command.index("--evidence-id") + 1],
            now,
        )
        if code == "OCR_RUNNER_FAILED":
            evidence = PPOCRAdapter(EmptyOCR()).analyze(
                case, context, target_image_id="img_02"
            )[0]
        else:
            assert code == "XMODAL_RUNNER_FAILED", (
                "Face must never start for a single image"
            )
            if candidate_enabled:
                assert command[command.index("--candidate-manifest") + 1] == str(
                    manifest
                )
                assert command[command.index("--qwen-model") + 1] == str(
                    tmp_path / "candidate-runtime/model"
                )
            else:
                assert "--candidate-manifest" not in command
            paths = [
                Path(command[i + 1])
                for i, v in enumerate(command)
                if v == "--upstream-evidence"
            ]
            assert len(paths) == 1 and paths[0].name == "evidence_ocr.json"
            upstream = tuple(
                Evidence.model_validate_json(p.read_bytes()) for p in paths
            )
            evidence = CrossModalAdapter(Similarity(), Reviewer()).analyze(
                case, context, target_image_id="img_02", upstream_evidence=upstream
            )[0]
        output.write_text(evidence.model_dump_json(), encoding="utf-8")
        return _ModuleResult(evidence, now, now, 0)

    monkeypatch.setattr(runner, "_run_module", run_module)
    original_analyze = runner.analyze

    def diagnostic_analyze(*args, **kwargs):
        try:
            return original_analyze(*args, **kwargs)
        except RealAnalysisError as error:
            # HTTP intentionally hides internal details; retain the cause in test failures.
            raise AssertionError("Synthetic analysis failed") from error

    monkeypatch.setattr(runner, "analyze", diagnostic_analyze)
    app = create_app(settings, real_analysis_runner=runner)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(
            transport=ASGITransport(app=app), base_url="http://inprocess"
        ) as client,
    ):
        assert (
            await client.post(
                "/api/cases/upload",
                data={"case_json": case.model_dump_json()},
                files=[("files", ("single.png", image.read_bytes(), "image/png"))],
            )
        ).status_code == 201
        response = await client.post(f"/api/cases/{case.case_id}/analyze")
        assert response.status_code == 200, response.text
        run = response.json()
        # Existing Run contract marks the orchestration completed; degradation
        # must remain explicit in the module ledger, never become model success.
        assert run["status"] == "completed"
        xmodal = next(m for m in run["modules"] if m["module_name"] == "cross_modal")
        assert xmodal["fallback_used"] is reviewer_fails
        assert xmodal["status"] == (
            "fallback_completed" if reviewer_fails else "completed"
        )
        face = next(m for m in run["modules"] if m["module_name"] == "mediapipe_face")
        assert (
            face["status"] == "skipped"
            and face["failure_code"] == "FACE_PAIR_NOT_APPLICABLE"
        )
        assert face["output_evidence_ids"] == [] and face["duration_ms"] is None
        evidence_response = await client.get(f"/api/runs/{run['run_id']}/evidence")
        report_response = await client.get(f"/api/runs/{run['run_id']}/report")
        assert evidence_response.status_code == report_response.status_code == 200
        assert len(evidence_response.json()) == 2
        report = report_response.json()
        assert report["overall"]["verdict"] == "insufficient"
        assert report["overall"]["input_quality"] == "degraded"
        visual = next(
            d for d in report["dimensions"] if d["dimension"] == "image_forensics"
        )
        assert visual["status"] == "unavailable" and visual["risk_score"] is None
        assert "可用于人脸几何核验的单人脸前后图" in report["missing_information"]
        cross_modal = next(
            d for d in report["dimensions"] if d["dimension"] == "cross_modal"
        )
        assert cross_modal["status"] == "insufficient"
        if analysis_limit == 2:
            again = await client.post(f"/api/cases/{case.case_id}/analyze")
            assert again.status_code == 200, again.text
            assert again.json()["run_id"] != run["run_id"]
            assert again.json()["report_id"] != run["report_id"]
            second_report = await client.get(
                f"/api/runs/{again.json()['run_id']}/report"
            )
            assert second_report.status_code == 200
            assert second_report.json()["run_id"] == again.json()["run_id"]
    assert (
        validations
        == [{"require_review": False, "require_face": False}] * analysis_limit
    )
    assert calls == ["OCR_RUNNER_FAILED", "XMODAL_RUNNER_FAILED"] * analysis_limit
    if candidate_enabled:
        with pytest.raises(
            RealAnalysisError, match="CANDIDATE_REQUEST_BUDGET_EXHAUSTED"
        ):
            original_analyze(case, now=datetime.now(timezone.utc))


def test_single_image_runtime_does_not_require_face_assets(tmp_path):
    import sys

    for name in ("case", "det", "rec"):
        (tmp_path / name).mkdir()
    runner = RealAnalysisRunner(
        ApiSettings(
            ocr_python=Path(sys.executable),
            ocr_detection_model_dir=tmp_path / "det",
            ocr_recognition_model_dir=tmp_path / "rec",
            mediapipe_python=tmp_path / "not-installed",
            mediapipe_task_model=tmp_path / "absent",
        )
    )
    runner._validate_runtime(tmp_path / "case", require_face=False)
    with pytest.raises(RealAnalysisError, match="MODEL_NOT_AVAILABLE"):
        runner._validate_runtime(tmp_path / "case", require_face=True)


def test_single_image_ocr_failure_stops_cross_modal_and_consumes_candidate_budget(
    tmp_path, monkeypatch, valid_case
):
    value = valid_case.model_dump(mode="json")
    value["post"]["images"] = [{**value["post"]["images"][-1], "role": "image"}]
    case = Case.model_validate(value)
    (tmp_path / "data" / case.case_id).mkdir(parents=True)
    runner = RealAnalysisRunner(
        ApiSettings(
            runtime_profile="local_fallback",
            data_root=tmp_path / "data",
            artifact_root=tmp_path / "runtime",
            xmodal_enabled=True,
            xmodal_candidate_manifest=tmp_path / "unused-candidate.json",
        )
    )
    monkeypatch.setattr(runner, "_validate_runtime", lambda *args, **kwargs: None)
    calls = []

    def fail_ocr(code, command, output):
        calls.append(code)
        raise RealAnalysisError("OCR_RUNNER_FAILED", "synthetic upstream failure")

    monkeypatch.setattr(runner, "_run_module", fail_ocr)
    with pytest.raises(RealAnalysisError, match="OCR_RUNNER_FAILED"):
        runner.analyze(case, now=datetime.now(timezone.utc))
    assert calls == ["OCR_RUNNER_FAILED"]
    with pytest.raises(RealAnalysisError, match="CANDIDATE_REQUEST_BUDGET_EXHAUSTED"):
        runner.analyze(case, now=datetime.now(timezone.utc))
    assert calls == ["OCR_RUNNER_FAILED"]
