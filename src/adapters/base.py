"""Shared model-adapter context and guarded file operations."""

from __future__ import annotations

import hashlib
import logging
import shutil
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath

from src.schemas.common import is_safe_identifier
from src.schemas.run import Run

from .publication import (
    PublicationClaim,
    PublicationConflictError,
    PublicationOwnershipError,
    claim_publication,
    finalize_publication,
    require_owned,
    rollback_publication,
)

LOGGER = logging.getLogger(__name__)


class AdapterError(RuntimeError):
    """An adapter failure with a stable machine-readable error code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass(frozen=True)
class AdapterRunContext:
    """Filesystem and Run facts required to emit one Evidence snapshot."""

    run: Run
    case_root: Path
    output_root: Path
    evidence_id: str
    created_at: datetime
    claim_ids: tuple[str, ...] = ()
    allow_artifact_overwrite: bool = False
    publication_claim: PublicationClaim | None = None

    def __post_init__(self) -> None:
        if not is_safe_identifier(self.evidence_id):
            raise ValueError("evidence_id is not safe for an artifact filename")
        if self.created_at.tzinfo is None or self.created_at.utcoffset() is None:
            raise ValueError("created_at must include a timezone offset")

    @property
    def resolved_case_root(self) -> Path:
        return self.case_root.resolve()

    @property
    def resolved_output_root(self) -> Path:
        return self.output_root.resolve()

    def resolve_input(self, relative_path: str) -> Path:
        """Resolve a Case path while rejecting symlink escapes from case_root."""
        candidate = (self.resolved_case_root / Path(relative_path)).resolve()
        try:
            candidate.relative_to(self.resolved_case_root)
        except ValueError as exc:
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                f"input path escapes case_root: {relative_path}",
            ) from exc
        if not candidate.is_file():
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                f"input file does not exist: {relative_path}",
            )
        return candidate

    def artifact_directory(self, case_id: str) -> PurePosixPath:
        if not is_safe_identifier(case_id):
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                "case_id is not safe for an artifact directory",
            )
        return PurePosixPath("artifacts", case_id, self.evidence_id)


@dataclass(frozen=True)
class ArtifactSetClaim:
    """Exclusive ownership of one Evidence artifact directory."""

    output_root: Path
    directory: PurePosixPath
    destination: Path
    publication: PublicationClaim
    output_root_existed: bool


def claim_artifact_set(
    *,
    output_root: Path,
    directory: PurePosixPath,
    overwrite: bool,
    publication_claim: PublicationClaim | None = None,
) -> ArtifactSetClaim:
    """Claim one artifact directory before model execution starts."""

    resolved_output_root = output_root.resolve()
    output_root_existed = resolved_output_root.exists()
    destination = _resolve_under_root(output_root, directory)
    if publication_claim is not None:
        if destination not in publication_claim.destinations:
            raise AdapterError(
                "ARTIFACT_CLAIM_CONFLICT",
                "external claim does not cover artifact directory",
            )
        borrowed = ArtifactSetClaim(
            resolved_output_root,
            directory,
            destination,
            publication_claim,
            output_root_existed,
        )
        _require_artifact_claim(borrowed)
        return borrowed
    try:
        publication = claim_publication((destination,), overwrite=overwrite)
    except PublicationConflictError as exc:
        raise AdapterError(
            "ARTIFACT_CLAIM_CONFLICT", "artifact directory is owned by another run"
        ) from exc
    except FileExistsError as exc:
        raise AdapterError(
            "ARTIFACT_EXISTS", f"artifact set already exists: {directory.as_posix()}"
        ) from exc
    except OSError as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "could not claim artifact directory"
        ) from exc
    return ArtifactSetClaim(
        resolved_output_root,
        directory,
        destination,
        publication,
        output_root_existed,
    )


def _require_artifact_claim(claim: ArtifactSetClaim) -> None:
    try:
        require_owned(claim.publication)
    except (OSError, PublicationOwnershipError) as exc:
        raise AdapterError(
            "ARTIFACT_CLAIM_LOST", "artifact transaction no longer owns its claim"
        ) from exc


def rollback_artifact_set_claim(claim: ArtifactSetClaim) -> None:
    """Rollback only while the caller still owns the exact claim token."""

    try:
        rollback_publication(claim.publication)
    except (OSError, PublicationOwnershipError) as exc:
        raise AdapterError(
            "ARTIFACT_CLAIM_LOST", "artifact transaction no longer owns its claim"
        ) from exc
    _prune_empty_artifact_parents(claim)


def _prune_empty_artifact_parents(claim: ArtifactSetClaim) -> None:
    """Remove only directories created by a failed claim and still empty."""

    current = claim.destination.parent
    while current != claim.output_root:
        try:
            current.rmdir()
        except OSError:
            return
        current = current.parent
    if not claim.output_root_existed:
        try:
            claim.output_root.rmdir()
        except OSError:
            pass


def finalize_artifact_set_claim(claim: ArtifactSetClaim) -> None:
    """Commit a fully validated artifact directory and release its claim."""

    try:
        finalize_publication(
            claim.publication,
            file_payloads={},
            required_directories=(claim.destination,),
        )
    except PublicationOwnershipError as exc:
        raise AdapterError(
            "ARTIFACT_CLAIM_LOST", "artifact transaction no longer owns its claim"
        ) from exc
    except (OSError, RuntimeError, ValueError) as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "could not finalize artifact transaction"
        ) from exc


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_under_root(root: Path, relative_path: PurePosixPath) -> Path:
    destination = (root.resolve() / Path(*relative_path.parts)).resolve()
    try:
        destination.relative_to(root.resolve())
    except ValueError as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "artifact path escapes output_root"
        ) from exc
    return destination


def write_artifact_set(
    *,
    output_root: Path,
    directory: PurePosixPath,
    payloads: dict[str, bytes],
    overwrite: bool,
    post_publish_validate: Callable[[], None] | None = None,
    claim: ArtifactSetClaim | None = None,
) -> dict[str, Path]:
    """Publish and optionally validate one complete Evidence artifact set."""
    if not payloads:
        raise AdapterError("ARTIFACT_WRITE_FAILED", "artifact set is empty")
    for filename, payload in payloads.items():
        path = PurePosixPath(filename)
        if (
            not filename
            or path.is_absolute()
            or len(path.parts) != 1
            or path.name != filename
            or filename in {".", ".."}
        ):
            raise AdapterError(
                "ARTIFACT_WRITE_FAILED", f"unsafe artifact filename: {filename}"
            )
        if not payload:
            raise AdapterError(
                "ARTIFACT_WRITE_FAILED", f"artifact payload is empty: {filename}"
            )

    expected_hashes = {
        filename: sha256_bytes(payload) for filename, payload in payloads.items()
    }
    destination = _resolve_under_root(output_root, directory)
    if claim is not None:
        if (
            claim.output_root != output_root.resolve()
            or claim.directory != directory
            or claim.destination != destination
        ):
            raise AdapterError(
                "ARTIFACT_WRITE_FAILED", "artifact claim does not match destination"
            )
        if overwrite:
            raise AdapterError(
                "ARTIFACT_WRITE_FAILED", "claimed publication must not overwrite twice"
            )
        _require_artifact_claim(claim)
    if destination.exists() and not overwrite:
        raise AdapterError(
            "ARTIFACT_EXISTS", f"artifact set already exists: {directory.as_posix()}"
        )
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "could not create artifact parent directory"
        ) from exc
    transaction_id = uuid.uuid4().hex
    staging = destination.with_name(f".{destination.name}.{transaction_id}.tmp")
    backup = destination.with_name(f".{destination.name}.{transaction_id}.bak")
    try:
        staging.mkdir()
    except OSError as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "could not create artifact staging directory"
        ) from exc
    try:
        for filename, payload in payloads.items():
            staged_path = staging / filename
            try:
                staged_path.write_bytes(payload)
            except OSError as exc:
                raise AdapterError(
                    "ARTIFACT_WRITE_FAILED",
                    f"could not write staged artifact: {filename}",
                ) from exc
            try:
                staged_hash = sha256_file(staged_path)
            except OSError as exc:
                raise AdapterError(
                    "DATA_INTEGRITY",
                    f"could not verify staged artifact: {filename}",
                ) from exc
            if staged_hash != expected_hashes[filename]:
                raise AdapterError(
                    "DATA_INTEGRITY",
                    f"staged artifact does not match in-memory payload: {filename}",
                )
    except AdapterError:
        _remove_tree_safely(staging, "staging cleanup after artifact failure")
        raise

    moved_existing = False
    if destination.exists():
        try:
            if claim is not None:
                _require_artifact_claim(claim)
            destination.replace(backup)
            moved_existing = True
        except (OSError, AdapterError) as exc:
            _remove_tree_safely(staging, "staging cleanup after backup failure")
            if isinstance(exc, AdapterError):
                raise
            raise AdapterError(
                "ARTIFACT_WRITE_FAILED", "could not back up existing artifact set"
            ) from exc
    try:
        if claim is not None:
            _require_artifact_claim(claim)
        staging.replace(destination)
    except (OSError, AdapterError) as exc:
        _remove_tree_safely(staging, "staging cleanup after publish failure")
        if moved_existing:
            _restore_backup_safely(backup, destination, claim=claim)
        if isinstance(exc, AdapterError):
            raise
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "could not publish complete artifact set"
        ) from exc

    published_paths = {filename: destination / filename for filename in payloads}
    try:
        if post_publish_validate is not None:
            post_publish_validate()
    except Exception:
        _remove_tree_safely(
            destination, "published artifact rollback after validation", claim=claim
        )
        if moved_existing:
            _restore_backup_safely(backup, destination, claim=claim)
        raise
    if moved_existing:
        _remove_tree_safely(backup, "backup cleanup after successful publish")

    return published_paths


def _remove_tree_safely(
    path: Path, context: str, *, claim: ArtifactSetClaim | None = None
) -> None:
    """Best-effort cleanup that never replaces the primary Adapter error."""
    if not path.exists():
        return
    try:
        if claim is not None:
            _require_artifact_claim(claim)
        shutil.rmtree(path)
    except OSError:
        LOGGER.warning("%s failed for %s", context, path, exc_info=True)


def _restore_backup_safely(
    backup: Path, destination: Path, *, claim: ArtifactSetClaim | None = None
) -> None:
    """Best-effort rollback that preserves the original publication error."""
    if not backup.exists():
        return
    try:
        if claim is not None:
            _require_artifact_claim(claim)
        backup.replace(destination)
    except OSError:
        LOGGER.warning(
            "artifact backup restoration failed from %s to %s",
            backup,
            destination,
            exc_info=True,
        )


def validate_evidence_artifacts(evidence: object, output_root: Path) -> None:
    """Recompute every declared Artifact hash from its published file."""
    from src.schemas.evidence import Evidence

    if not isinstance(evidence, Evidence):
        raise TypeError("evidence must be an Evidence instance")
    for artifact in evidence.provenance.artifacts:
        relative_path = PurePosixPath(artifact.path)
        artifact_path = _resolve_under_root(output_root, relative_path)
        if not artifact_path.is_file():
            raise AdapterError(
                "DATA_INTEGRITY", f"artifact does not exist: {artifact.path}"
            )
        try:
            actual_hash = sha256_file(artifact_path)
        except OSError as exc:
            raise AdapterError(
                "DATA_INTEGRITY",
                f"artifact cannot be read for SHA-256 verification: {artifact.path}",
            ) from exc
        if actual_hash != artifact.sha256:
            raise AdapterError(
                "DATA_INTEGRITY",
                f"artifact does not match declared SHA-256: {artifact.path}",
            )
