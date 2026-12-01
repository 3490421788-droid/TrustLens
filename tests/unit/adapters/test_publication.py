from pathlib import Path

import pytest

import src.adapters.publication as publication_module
from src.adapters.publication import (
    PublicationConflictError,
    PublicationOwnershipError,
    claim_publication,
    finalize_publication,
    rollback_publication,
)


def test_rollback_rechecks_owner_at_delete_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "artifact"
    destination.mkdir()
    (destination / "old.txt").write_bytes(b"old")
    claim = claim_publication((destination,), overwrite=True)
    destination.mkdir()
    (destination / "own.txt").write_bytes(b"own")
    original = publication_module._remove

    def switch_before_remove(path: Path, **kwargs: object) -> None:
        if path == destination:
            claim.claims[0].write_bytes(b"new owner")
            (destination / "new-owner.txt").write_bytes(b"preserve")
        original(path, **kwargs)

    monkeypatch.setattr(publication_module, "_remove", switch_before_remove)
    with pytest.raises(PublicationOwnershipError):
        rollback_publication(claim)
    assert (destination / "new-owner.txt").read_bytes() == b"preserve"
    assert claim.claims[0].read_bytes() == b"new owner"
    assert (claim.backups[0] / "old.txt").read_bytes() == b"old"


def test_rollback_rechecks_owner_between_targets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = tmp_path / "first.json", tmp_path / "second.json"
    claim = claim_publication((first, second), overwrite=False)
    first.write_bytes(b"own")
    second.write_bytes(b"own")
    original = publication_module._remove

    def switch_after_first(path: Path, **kwargs: object) -> None:
        original(path, **kwargs)
        if path == first:
            claim.claims[1].write_bytes(b"new owner")
            second.write_bytes(b"preserve")

    monkeypatch.setattr(publication_module, "_remove", switch_after_first)
    with pytest.raises(PublicationOwnershipError):
        rollback_publication(claim)
    assert second.read_bytes() == b"preserve"


def test_three_target_claim_is_exclusive_and_success_has_no_residue(
    tmp_path: Path,
) -> None:
    evidence = tmp_path / "evidence.json"
    runtime = tmp_path / "runtime.json"
    artifact = tmp_path / "artifacts" / "case" / "EV"
    evidence.write_bytes(b"OLD-EVIDENCE")
    runtime.write_bytes(b"OLD-RUNTIME")
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"OLD-ARTIFACT")
    claim = claim_publication((evidence, runtime, artifact), overwrite=True)
    with pytest.raises(PublicationConflictError, match="PUBLICATION_IN_PROGRESS"):
        claim_publication((evidence, runtime, artifact), overwrite=True)
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"NEW-ARTIFACT")
    finalize_publication(
        claim,
        file_payloads={evidence: b"NEW-EVIDENCE", runtime: b"NEW-RUNTIME"},
        required_directories=(artifact,),
    )
    assert evidence.read_bytes() == b"NEW-EVIDENCE"
    assert runtime.read_bytes() == b"NEW-RUNTIME"
    assert (artifact / "raw_output.json").read_bytes() == b"NEW-ARTIFACT"
    assert not list(tmp_path.rglob("*.publishing.claim"))
    assert not list(tmp_path.rglob("*.committed"))
    assert not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.bak"))


def test_lost_claim_preserves_artifact_and_backups(tmp_path: Path) -> None:
    evidence = tmp_path / "evidence.json"
    artifact = tmp_path / "artifacts" / "case" / "EV"
    evidence.write_bytes(b"OLD-EVIDENCE")
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"OLD-ARTIFACT")
    claim = claim_publication((evidence, artifact), overwrite=True)
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"NEW-ARTIFACT")
    claim.claims[0].write_bytes(b"foreign")
    with pytest.raises(PublicationOwnershipError, match="PUBLICATION_CLAIM_LOST"):
        finalize_publication(
            claim,
            file_payloads={evidence: b"NEW-EVIDENCE"},
            required_directories=(artifact,),
        )
    assert (artifact / "raw_output.json").read_bytes() == b"NEW-ARTIFACT"
    assert any(path is not None and path.exists() for path in claim.backups)


def test_runtime_write_failure_restores_all_old_targets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence = tmp_path / "evidence.json"
    runtime = tmp_path / "runtime.json"
    artifact = tmp_path / "artifacts" / "case" / "EV"
    evidence.write_bytes(b"OLD-EVIDENCE")
    runtime.write_bytes(b"OLD-RUNTIME")
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"OLD-ARTIFACT")
    claim = claim_publication((evidence, runtime, artifact), overwrite=True)
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"NEW-ARTIFACT")
    original = Path.write_bytes

    def fail_runtime(path: Path, payload: bytes) -> int:
        if path.name.startswith(".runtime.json.") and path.name.endswith(".tmp"):
            raise OSError("runtime write failed")
        return original(path, payload)

    monkeypatch.setattr(Path, "write_bytes", fail_runtime)
    with pytest.raises(OSError, match="runtime write failed"):
        finalize_publication(
            claim,
            file_payloads={evidence: b"NEW-EVIDENCE", runtime: b"NEW-RUNTIME"},
            required_directories=(artifact,),
        )
    assert evidence.read_bytes() == b"OLD-EVIDENCE"
    assert runtime.read_bytes() == b"OLD-RUNTIME"
    assert (artifact / "raw_output.json").read_bytes() == b"OLD-ARTIFACT"
    assert not list(tmp_path.rglob("*.publishing.claim"))
    assert not list(tmp_path.rglob("*.committed"))
    assert not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.bak"))


def test_commit_journal_failure_rolls_back_all_targets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evidence = tmp_path / "evidence.json"
    runtime = tmp_path / "runtime.json"
    artifact = tmp_path / "artifacts" / "case" / "EV"
    evidence.write_bytes(b"OLD-EVIDENCE")
    runtime.write_bytes(b"OLD-RUNTIME")
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"OLD-ARTIFACT")
    claim = claim_publication((evidence, runtime, artifact), overwrite=True)
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"NEW-ARTIFACT")
    original_replace = Path.replace

    def fail_commit_journal(path: Path, target: Path) -> Path:
        if Path(target) == claim.commit_journal:
            raise OSError("injected commit journal failure")
        return original_replace(path, target)

    monkeypatch.setattr(Path, "replace", fail_commit_journal)
    with pytest.raises(OSError, match="commit journal failure"):
        finalize_publication(
            claim,
            file_payloads={evidence: b"NEW-EVIDENCE", runtime: b"NEW-RUNTIME"},
            required_directories=(artifact,),
        )
    assert evidence.read_bytes() == b"OLD-EVIDENCE"
    assert runtime.read_bytes() == b"OLD-RUNTIME"
    assert (artifact / "raw_output.json").read_bytes() == b"OLD-ARTIFACT"
    assert not list(tmp_path.rglob("*.publishing.claim"))
    assert not list(tmp_path.rglob("*.committed"))
    assert not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.bak"))


@pytest.mark.parametrize("failed_claim_index", [0, 1, 2])
def test_post_commit_claim_release_failure_is_success_and_next_claim_recovers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failed_claim_index: int,
) -> None:
    evidence = tmp_path / "evidence.json"
    runtime = tmp_path / "runtime.json"
    artifact = tmp_path / "artifacts" / "case" / "EV"
    evidence.write_bytes(b"OLD-EVIDENCE")
    runtime.write_bytes(b"OLD-RUNTIME")
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"OLD-ARTIFACT")
    claim = claim_publication((evidence, runtime, artifact), overwrite=True)
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"NEW-ARTIFACT")
    original_unlink = Path.unlink
    claim_index = 0

    def fail_one_claim(path: Path, *args: object, **kwargs: object) -> None:
        nonlocal claim_index
        if path in claim.claims:
            current_index = claim_index
            claim_index += 1
            if current_index == failed_claim_index:
                raise OSError("injected post-commit claim release failure")
        original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail_one_claim)
    finalize_publication(
        claim,
        file_payloads={evidence: b"NEW-EVIDENCE", runtime: b"NEW-RUNTIME"},
        required_directories=(artifact,),
    )
    assert evidence.read_bytes() == b"NEW-EVIDENCE"
    assert runtime.read_bytes() == b"NEW-RUNTIME"
    assert (artifact / "raw_output.json").read_bytes() == b"NEW-ARTIFACT"
    assert len([path for path in claim.claims if path.exists()]) == 1
    assert claim.commit_journal.is_file()
    assert not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.bak"))

    monkeypatch.setattr(Path, "unlink", original_unlink)
    retry = claim_publication((evidence, runtime, artifact), overwrite=True)
    assert not any(
        path.is_file() and path.read_bytes() == claim.token for path in claim.claims
    )
    assert not claim.commit_journal.exists()
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"RETRY-ARTIFACT")
    finalize_publication(
        retry,
        file_payloads={evidence: b"RETRY-EVIDENCE", runtime: b"RETRY-RUNTIME"},
        required_directories=(artifact,),
    )
    assert evidence.read_bytes() == b"RETRY-EVIDENCE"
    assert runtime.read_bytes() == b"RETRY-RUNTIME"
    assert (artifact / "raw_output.json").read_bytes() == b"RETRY-ARTIFACT"
    assert not list(tmp_path.rglob("*.publishing.claim"))
    assert not list(tmp_path.rglob("*.committed"))
    assert not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.bak"))


@pytest.mark.parametrize("failed_backup_index", [0, 1, 2])
def test_post_commit_backup_cleanup_failure_is_success_and_next_retry_collects_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failed_backup_index: int,
) -> None:
    evidence = tmp_path / "evidence.json"
    runtime = tmp_path / "runtime.json"
    artifact = tmp_path / "artifacts" / "case" / "EV"
    evidence.write_bytes(b"OLD-EVIDENCE")
    runtime.write_bytes(b"OLD-RUNTIME")
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"OLD-ARTIFACT")
    claim = claim_publication((evidence, runtime, artifact), overwrite=True)
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"NEW-ARTIFACT")
    original_remove = publication_module._remove
    backup_index = 0

    def fail_one_backup(path: Path) -> None:
        nonlocal backup_index
        if path.suffix == ".bak":
            current_index = backup_index
            backup_index += 1
            if current_index == failed_backup_index:
                raise OSError("injected committed-backup cleanup failure")
        original_remove(path)

    monkeypatch.setattr(publication_module, "_remove", fail_one_backup)
    finalize_publication(
        claim,
        file_payloads={evidence: b"NEW-EVIDENCE", runtime: b"NEW-RUNTIME"},
        required_directories=(artifact,),
    )

    assert evidence.read_bytes() == b"NEW-EVIDENCE"
    assert runtime.read_bytes() == b"NEW-RUNTIME"
    assert (artifact / "raw_output.json").read_bytes() == b"NEW-ARTIFACT"
    assert not list(tmp_path.rglob("*.publishing.claim"))
    assert len(list(tmp_path.rglob("*.bak"))) == 1

    monkeypatch.setattr(publication_module, "_remove", original_remove)
    retry = claim_publication((evidence, runtime, artifact), overwrite=True)
    assert not any(backup is not None and backup.exists() for backup in claim.backups)
    artifact.mkdir(parents=True)
    (artifact / "raw_output.json").write_bytes(b"RETRY-ARTIFACT")
    finalize_publication(
        retry,
        file_payloads={evidence: b"RETRY-EVIDENCE", runtime: b"RETRY-RUNTIME"},
        required_directories=(artifact,),
    )
    assert evidence.read_bytes() == b"RETRY-EVIDENCE"
    assert runtime.read_bytes() == b"RETRY-RUNTIME"
    assert (artifact / "raw_output.json").read_bytes() == b"RETRY-ARTIFACT"
    assert not list(tmp_path.rglob("*.publishing.claim"))
    assert not list(tmp_path.rglob("*.tmp"))
    assert not list(tmp_path.rglob("*.bak"))
