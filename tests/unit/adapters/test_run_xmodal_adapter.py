from __future__ import annotations

from pathlib import Path

import pytest

from scripts import run_xmodal_adapter
from src.schemas import Case, Run


def build_inputs(tmp_path: Path) -> tuple[Path, Path, Path, Path, list[str]]:
    case = Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "case_cli_xmodal",
            "source_type": "fixture",
            "post": {
                "content": "fixture",
                "images": [
                    {
                        "image_id": "img_after",
                        "path": "after.png",
                        "role": "after",
                        "sha256": "0" * 64,
                    }
                ],
            },
            "comments": [],
            "metadata": {
                "platform": "fixture",
                "product_name": None,
                "ingested_at": "2026-08-10T09:00:00+08:00",
            },
        }
    )
    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "run_cli_xmodal",
            "case_id": case.case_id,
            "status": "analyzing",
            "runtime_profile": "local_fallback",
            "created_at": "2026-08-10T09:00:00+08:00",
            "started_at": "2026-08-10T09:00:01+08:00",
            "finished_at": None,
            "duration_ms": None,
            "modules": [],
            "report_id": None,
            "failure_code": None,
        }
    )
    case_file = tmp_path / "case.json"
    run_file = tmp_path / "run.json"
    case_file.write_text(case.model_dump_json(), encoding="utf-8", newline="\n")
    run_file.write_text(run.model_dump_json(), encoding="utf-8", newline="\n")
    case_root = tmp_path / "case-root"
    case_root.mkdir()
    output_root = tmp_path / "output-root"
    model_root = tmp_path / "models"
    siglip = model_root / "siglip"
    qwen = model_root / "qwen"
    siglip.mkdir(parents=True)
    qwen.mkdir()
    output = tmp_path / "evidence.json"
    args = [
        "--case",
        str(case_file),
        "--run",
        str(run_file),
        "--case-root",
        str(case_root),
        "--output-root",
        str(output_root),
        "--target-image-id",
        "img_after",
        "--siglip-model",
        str(siglip),
        "--qwen-model",
        str(qwen),
        "--evidence-id",
        "EV_CLI_XMODAL",
        "--created-at",
        "2026-08-10T09:00:02+08:00",
        "--output",
        str(output),
    ]
    return output, output_root, case_file, run_file, args


class FakeModelBackend:
    def __init__(self, path: Path) -> None:
        self.path = path


class FakeEvidence:
    def __init__(self, evidence_id: str = "EV_CLI_XMODAL") -> None:
        self.evidence_id = evidence_id

    def model_dump_json(self, *, indent: int) -> str:
        return f'{{\n  "evidence_id": "{self.evidence_id}"\n}}'


class FakeAdapter:
    calls = 0

    def __init__(self, similarity, reviewer) -> None:
        self.similarity = similarity
        self.reviewer = reviewer

    def analyze(self, case, context, **kwargs):
        type(self).calls += 1
        assert context.allow_artifact_overwrite is False
        relative = context.artifact_directory(case.case_id)
        destination = context.resolved_output_root / Path(*relative.parts)
        destination.mkdir(parents=True)
        (destination / "cross_modal_raw.json").write_bytes(b"new-artifact")
        return [FakeEvidence()]


@pytest.fixture
def fake_cli(monkeypatch: pytest.MonkeyPatch):
    import src.adapters

    FakeAdapter.calls = 0
    monkeypatch.setattr(src.adapters, "CrossModalAdapter", FakeAdapter)
    monkeypatch.setattr(src.adapters, "SiglipSimilarityBackend", FakeModelBackend)
    monkeypatch.setattr(src.adapters, "QwenCrossModalReviewer", FakeModelBackend)


def artifact_directory(output_root: Path) -> Path:
    return output_root / "artifacts" / "case_cli_xmodal" / "EV_CLI_XMODAL"


@pytest.mark.parametrize("reject", [False, True])
def test_explicit_candidate_selection_and_identity_rejection_cleanup(
    tmp_path, fake_cli, monkeypatch, reject
):
    from types import SimpleNamespace

    from src.adapters import qwen9b_candidate

    output, _output_root, _, _, args = build_inputs(tmp_path)
    manifest = tmp_path / "candidate.json"
    manifest.write_text("{}", encoding="utf-8")
    events = []
    qwen = Path(args[args.index("--qwen-model") + 1])

    class Candidate:
        def __init__(self, path):
            events.append(path)
            if reject:
                raise ValueError("CANDIDATE_PROMPT_CHANGED")
            self.spec = SimpleNamespace(model_root=qwen)

    monkeypatch.setattr(qwen9b_candidate, "Qwen9bCandidateReviewer", Candidate)
    if reject:
        with pytest.raises(ValueError, match="CANDIDATE_PROMPT_CHANGED"):
            run_xmodal_adapter.main([*args, "--candidate-manifest", str(manifest)])
        assert FakeAdapter.calls == 0
        assert not output.exists()
    else:
        assert (
            run_xmodal_adapter.main([*args, "--candidate-manifest", str(manifest)]) == 0
        )
        assert FakeAdapter.calls == 1 and output.exists()
    assert events == [manifest]
    assert not list(tmp_path.rglob("*.publishing.claim"))


def test_preexisting_output_stops_before_models_and_artifacts(
    tmp_path: Path, fake_cli: None
) -> None:
    output, output_root, _, _, args = build_inputs(tmp_path)
    output.write_bytes(b"ORIGINAL")

    with pytest.raises(FileExistsError, match="output already exists"):
        run_xmodal_adapter.main(args)

    assert FakeAdapter.calls == 0
    assert output.read_bytes() == b"ORIGINAL"
    assert not artifact_directory(output_root).exists()


def test_evidence_write_failure_rolls_back_artifact_and_allows_retry(
    tmp_path: Path, fake_cli: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    output, output_root, _, _, args = build_inputs(tmp_path)
    original_write_text = Path.write_text

    def fail_evidence_write(path: Path, *values, **kwargs):
        if path.name.startswith(".evidence.json.") and path.name.endswith(".tmp"):
            raise OSError("fixture evidence write failure")
        return original_write_text(path, *values, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_evidence_write)
    with pytest.raises(OSError, match="evidence write failure"):
        run_xmodal_adapter.main(args)

    assert not output.exists()
    assert not artifact_directory(output_root).exists()
    monkeypatch.setattr(Path, "write_text", original_write_text)
    assert run_xmodal_adapter.main(args) == 0
    assert output.read_text(encoding="utf-8").endswith("\n")
    assert artifact_directory(output_root).is_dir()


def test_overwrite_finalize_failure_restores_old_output_and_artifact(
    tmp_path: Path, fake_cli: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    output, output_root, _, _, args = build_inputs(tmp_path)
    output.write_bytes(b"OLD-EVIDENCE")
    artifact = artifact_directory(output_root)
    artifact.mkdir(parents=True)
    old_artifact = artifact / "cross_modal_raw.json"
    old_artifact.write_bytes(b"OLD-ARTIFACT")
    original_replace = Path.replace

    def fail_evidence_finalize(path: Path, target: Path):
        if path.name.startswith(".evidence.json.") and path.name.endswith(".tmp"):
            raise OSError("fixture evidence replace failure")
        return original_replace(path, target)

    monkeypatch.setattr(Path, "replace", fail_evidence_finalize)
    with pytest.raises(OSError, match="evidence replace failure"):
        run_xmodal_adapter.main([*args, "--overwrite"])

    assert output.read_bytes() == b"OLD-EVIDENCE"
    assert old_artifact.read_bytes() == b"OLD-ARTIFACT"
    assert not list(tmp_path.rglob("*.bak"))
    assert not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.publishing.claim"))


def test_second_overwrite_cannot_take_claim_after_artifact_publication(
    tmp_path: Path,
) -> None:
    output = tmp_path / "evidence.json"
    output.write_bytes(b"OLD-EVIDENCE")
    artifact = tmp_path / "artifacts" / "case" / "EV"
    artifact.mkdir(parents=True)
    (artifact / "raw.json").write_bytes(b"OLD-ARTIFACT")
    first = run_xmodal_adapter._claim_publication(
        output=output,
        artifact_directory=artifact,
        overwrite=True,
        transaction_id="tx1",
    )
    artifact.mkdir(parents=True)
    (artifact / "raw.json").write_bytes(b"TX1-ARTIFACT")

    with pytest.raises(
        run_xmodal_adapter.PublicationConflictError,
        match="PUBLICATION_IN_PROGRESS",
    ):
        run_xmodal_adapter._claim_publication(
            output=output,
            artifact_directory=artifact,
            overwrite=True,
            transaction_id="tx2",
        )

    assert run_xmodal_adapter._claim_is_owned(first) is True
    assert (artifact / "raw.json").read_bytes() == b"TX1-ARTIFACT"
    assert first.output_backup is not None and first.output_backup.is_file()
    assert first.artifact_backup is not None and first.artifact_backup.is_dir()
    run_xmodal_adapter._finalize_publication(
        evidence=FakeEvidence("TX1"),
        output=output,
        artifact_directory=artifact,
        claim=first,
    )
    assert '"TX1"' in output.read_text(encoding="utf-8")
    assert (artifact / "raw.json").read_bytes() == b"TX1-ARTIFACT"
    assert not list(tmp_path.rglob("*.publishing.claim"))
    assert not list(tmp_path.rglob("*.bak"))
    assert not list(tmp_path.rglob("*.tmp"))

    second = run_xmodal_adapter._claim_publication(
        output=output,
        artifact_directory=artifact,
        overwrite=True,
        transaction_id="tx2-retry",
    )
    artifact.mkdir(parents=True)
    (artifact / "raw.json").write_bytes(b"TX2-ARTIFACT")
    run_xmodal_adapter._finalize_publication(
        evidence=FakeEvidence("TX2"),
        output=output,
        artifact_directory=artifact,
        claim=second,
    )
    assert '"TX2"' in output.read_text(encoding="utf-8")
    assert (artifact / "raw.json").read_bytes() == b"TX2-ARTIFACT"
    assert not list(tmp_path.rglob("*.publishing.claim"))
    assert not list(tmp_path.rglob("*.bak"))
    assert not list(tmp_path.rglob("*.tmp"))


def test_cli_second_overwrite_stops_before_models_when_claim_is_active(
    tmp_path: Path, fake_cli: None
) -> None:
    output, output_root, _, _, args = build_inputs(tmp_path)
    artifact = artifact_directory(output_root)
    first = run_xmodal_adapter._claim_publication(
        output=output,
        artifact_directory=artifact,
        overwrite=True,
        transaction_id="active-cli",
    )

    with pytest.raises(
        run_xmodal_adapter.PublicationConflictError,
        match="PUBLICATION_IN_PROGRESS",
    ):
        run_xmodal_adapter.main([*args, "--overwrite"])

    assert FakeAdapter.calls == 0
    assert run_xmodal_adapter._claim_is_owned(first) is True
    assert not output.exists()
    assert not artifact.exists()
    run_xmodal_adapter._rollback_publication(
        claim=first,
        output=output,
        artifact_directory=artifact,
        artifact_published=False,
    )
    assert not list(tmp_path.rglob("*.publishing.claim"))


def test_same_artifact_with_different_output_is_also_exclusive(tmp_path: Path) -> None:
    artifact = tmp_path / "artifacts" / "case" / "EV"
    first_output = tmp_path / "first.json"
    second_output = tmp_path / "second.json"
    first = run_xmodal_adapter._claim_publication(
        output=first_output,
        artifact_directory=artifact,
        overwrite=False,
        transaction_id="tx-artifact-1",
    )

    with pytest.raises(
        run_xmodal_adapter.PublicationConflictError,
        match="PUBLICATION_IN_PROGRESS",
    ):
        run_xmodal_adapter._claim_publication(
            output=second_output,
            artifact_directory=artifact,
            overwrite=True,
            transaction_id="tx-artifact-2",
        )

    assert run_xmodal_adapter._claim_is_owned(first) is True
    assert not run_xmodal_adapter._claim_path(second_output).exists()
    run_xmodal_adapter._rollback_publication(
        claim=first,
        output=first_output,
        artifact_directory=artifact,
        artifact_published=False,
    )
    assert not list(tmp_path.rglob("*.publishing.claim"))


def test_overwrite_rejects_legacy_active_marker(tmp_path: Path) -> None:
    output = tmp_path / "evidence.json"
    output.write_bytes(b'{"status":"publishing","transaction_id":"old"}\n')
    artifact = tmp_path / "artifacts" / "case" / "EV"

    with pytest.raises(
        run_xmodal_adapter.PublicationConflictError,
        match="PUBLICATION_IN_PROGRESS",
    ):
        run_xmodal_adapter._claim_publication(
            output=output,
            artifact_directory=artifact,
            overwrite=True,
            transaction_id="new",
        )

    assert output.read_bytes() == (b'{"status":"publishing","transaction_id":"old"}\n')
    assert not list(tmp_path.rglob("*.publishing.claim"))


def test_lost_claim_never_deletes_published_artifact(tmp_path: Path) -> None:
    output = tmp_path / "evidence.json"
    artifact = tmp_path / "artifacts" / "case" / "EV"
    claim = run_xmodal_adapter._claim_publication(
        output=output,
        artifact_directory=artifact,
        overwrite=False,
        transaction_id="owner",
    )
    artifact.mkdir(parents=True)
    published = artifact / "raw.json"
    published.write_bytes(b"PUBLISHED")
    claim.artifact_claim.write_bytes(b"different-owner")

    with pytest.raises(
        run_xmodal_adapter.PublicationOwnershipError,
        match="PUBLICATION_CLAIM_LOST",
    ):
        run_xmodal_adapter._finalize_publication(
            evidence=FakeEvidence("OWNER"),
            output=output,
            artifact_directory=artifact,
            claim=claim,
        )

    assert published.read_bytes() == b"PUBLISHED"
    assert not output.exists()
