from __future__ import annotations

import hashlib
import io
from datetime import datetime
from pathlib import Path

from PIL import Image

from src.adapters import (
    AdapterRunContext,
    MediaPipeFaceAdapter,
    MediaPipePairResult,
    validate_evidence_artifacts,
)
from src.schemas import (
    Case,
    Run,
    validate_evidence_context,
    validate_run_evidence_references,
)


class IntegrationFakeBackend:
    model_revision = "mediapipe==integration-fixture"

    def analyze_pair(
        self, before_bytes: bytes, after_bytes: bytes
    ) -> MediaPipePairResult:
        assert before_bytes.startswith(b"\x89PNG")
        assert after_bytes.startswith(b"\x89PNG")
        return MediaPipePairResult(
            raw_geometry_score=0.012,
            risk_score=0.4,
            finding="integration fixture geometry result",
            alignment_png=b"integration-alignment-png",
            raw_output_json=b'{"fixture":"integration"}\n',
            alignment_matrix=(1.0, 0.0, 4.0, 0.0, 1.0, 8.0),
            output_width=640,
            output_height=480,
            evidence_strength="medium",
            input_quality="acceptable",
            relation_status="insufficient",
            limitations=("FakeBackend contract integration only",),
        )

    def health_check(self) -> dict[str, object]:
        return {"status": "ready"}

    def close(self) -> None:
        return None


def _png_bytes(color: tuple[int, int, int]) -> bytes:
    image = Image.new("RGB", (8, 8), color)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_shared_run_accepts_mediapipe_fake_evidence_and_artifacts(
    tmp_path: Path,
) -> None:
    before_path = tmp_path / "before.png"
    after_path = tmp_path / "after.png"
    before_path.write_bytes(_png_bytes((32, 64, 96)))
    after_path.write_bytes(_png_bytes((40, 72, 104)))

    case = Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "case_int_face_001",
            "source_type": "fixture",
            "post": {
                "content": "A/B contract integration fixture",
                "images": [
                    {
                        "image_id": "img_before",
                        "path": before_path.name,
                        "role": "before",
                        "sha256": _sha256(before_path),
                    },
                    {
                        "image_id": "img_after",
                        "path": after_path.name,
                        "role": "after",
                        "sha256": _sha256(after_path),
                    },
                ],
            },
            "comments": [],
            "metadata": {
                "platform": "synthetic",
                "product_name": None,
                "ingested_at": "2026-08-07T15:00:00+08:00",
            },
        }
    )
    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "run_int_face_001",
            "case_id": case.case_id,
            "status": "analyzing",
            "runtime_profile": "local_fixture",
            "created_at": "2026-08-07T15:00:00+08:00",
            "started_at": "2026-08-07T15:00:01+08:00",
            "finished_at": None,
            "duration_ms": None,
            "modules": [
                {
                    "module_name": "mediapipe_face",
                    "status": "completed",
                    "started_at": "2026-08-07T15:00:01+08:00",
                    "finished_at": "2026-08-07T15:00:02+08:00",
                    "duration_ms": 1000,
                    "retry_count": 0,
                    "timeout_ms": 5000,
                    "model_profile": "integration_fake_backend",
                    "failure_code": None,
                    "fallback_used": False,
                    "is_precomputed": False,
                    "output_evidence_ids": ["EV_INT_FACE_001"],
                }
            ],
            "report_id": None,
            "failure_code": None,
        }
    )
    context = AdapterRunContext(
        run=run,
        case_root=tmp_path,
        output_root=tmp_path,
        evidence_id="EV_INT_FACE_001",
        created_at=datetime.fromisoformat("2026-08-07T15:00:02+08:00"),
        claim_ids=("claim_fixture",),
    )

    evidence_list = MediaPipeFaceAdapter(IntegrationFakeBackend()).analyze(
        case, context
    )
    evidence = evidence_list[0]

    validate_evidence_context(case, run, evidence_list)
    validate_run_evidence_references(run, evidence_list)
    validate_evidence_artifacts(evidence, tmp_path)

    assert evidence.provenance.input_sha256 == _sha256(after_path)
    assert [ref.target_id for ref in evidence.provenance.source_refs] == [
        "img_before",
        "img_after",
    ]
    assert [artifact.kind.value for artifact in evidence.provenance.artifacts] == [
        "alignment",
        "raw_output",
    ]
    assert [step.operation for step in evidence.localization.transform_chain] == [
        "color_convert",
        "align",
    ]
    for artifact in evidence.provenance.artifacts:
        assert artifact.sha256 == _sha256(tmp_path / artifact.path)
