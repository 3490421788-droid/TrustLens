from __future__ import annotations

import io
import json
import shutil
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PIL import Image

import src.adapters.review_forensics as review_module
from src.adapters import AdapterError, IMLViTAdapter, IMLViTResult
from tests.unit.adapters.test_iml_vit import build_case_and_run, build_context
from tests.unit.adapters.test_review_forensics import (
    _adapter,
    _build_case_and_run,
    _context,
)


def test_iml_rejects_valid_png_that_contradicts_raw_statistics(tmp_path) -> None:
    """The mask/raw semantic-integrity gate rejects contradictory statistics."""
    buffer = io.BytesIO()
    Image.new("L", (1024, 1024), 255).save(buffer, format="PNG")
    raw = {
        "schema_version": "iml_vit_raw_v1",
        "mask_shape": [1, 1, 1024, 1024],
        "mask_min": 0.0,
        "mask_max": 0.1,
        "mask_mean": 0.0,
        "fraction_above_threshold": 0.0,
        "threshold": 0.5,
    }
    result = IMLViTResult(
        mask_png=buffer.getvalue(),
        raw_output_json=(json.dumps(raw) + "\n").encode(),
        mask_min=0.0,
        mask_max=0.1,
        mask_mean=0.0,
        fraction_above_threshold=0.0,
        threshold=0.5,
        source_mode="RGB",
        original_width=1024,
        original_height=1024,
    )
    backend = SimpleNamespace(
        model_revision="probe",
        analyze_image=lambda _: result,
        health_check=dict,
    )
    case, run = build_case_and_run(tmp_path)

    with pytest.raises(AdapterError) as captured:
        IMLViTAdapter(backend, "img_after").analyze(case, build_context(tmp_path, run))

    assert captured.value.code == "MODEL_OUTPUT_INVALID"
    assert not (tmp_path / "artifacts").exists()


def test_review_rollback_preserves_replacement_owner_directory(
    tmp_path, monkeypatch
) -> None:
    """A lost ownership token prevents rollback from deleting the new owner."""
    case, run = _build_case_and_run()
    original_context = _context(tmp_path, run)
    original_evidence = _adapter().analyze(case, original_context)[0]
    destination = (
        tmp_path / "output" / original_evidence.provenance.artifacts[0].path
    ).parent
    original_raw = (destination / "raw_output.json").read_bytes()

    def replace_owner_then_fail(*_args, **_kwargs) -> None:
        shutil.rmtree(destination)
        destination.mkdir(parents=True)
        (destination / "new-owner.txt").write_text("new-owner", encoding="utf-8")
        claim_path = destination.with_name(f".{destination.name}.publishing.claim")
        claim_path.write_text("replacement-owner\n", encoding="utf-8")
        raise review_module.AdapterError("DATA_INTEGRITY", "review probe")

    monkeypatch.setattr(
        review_module, "validate_evidence_artifacts", replace_owner_then_fail
    )
    overwrite_context = replace(_context(tmp_path, run), allow_artifact_overwrite=True)

    try:
        _adapter().analyze(case, overwrite_context)
    except review_module.AdapterError as error:
        assert error.code == "ARTIFACT_CLAIM_LOST"
    else:
        raise AssertionError("probe expected ARTIFACT_CLAIM_LOST")

    assert (destination / "new-owner.txt").read_text(encoding="utf-8") == "new-owner"
    assert not (destination / "raw_output.json").exists()
    assert original_raw
