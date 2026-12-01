"""Exclusive multi-target publication transaction for Adapter CLIs."""

from __future__ import annotations

import json
import logging
import re
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

LOGGER = logging.getLogger(__name__)
_BACKUP_TRANSACTION_ID = re.compile(r"[0-9a-f]{32}")


class PublicationConflictError(RuntimeError):
    """A target is owned by another active publication."""


class PublicationOwnershipError(RuntimeError):
    """This transaction no longer owns every claim."""


@dataclass(frozen=True)
class PublicationClaim:
    transaction_id: str
    token: bytes
    destinations: tuple[Path, ...]
    claims: tuple[Path, ...]
    backups: tuple[Path | None, ...]
    commit_journal: Path


def _claim_path(destination: Path) -> Path:
    return destination.with_name(f".{destination.name}.publishing.claim")


def _claim_token(transaction_id: str, commit_journal: Path) -> bytes:
    return (
        json.dumps(
            {
                "commit_journal": str(commit_journal),
                "transaction_id": transaction_id,
            },
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        )
        + "\n"
    ).encode("ascii")


def _committed_journal(token: bytes, allowed_parents: set[Path]) -> Path | None:
    try:
        payload = json.loads(token.decode("ascii"))
        if not isinstance(payload, dict) or set(payload) != {
            "commit_journal",
            "transaction_id",
        }:
            return None
        transaction_id = payload["transaction_id"]
        journal_value = payload["commit_journal"]
        if (
            not isinstance(transaction_id, str)
            or _BACKUP_TRANSACTION_ID.fullmatch(transaction_id) is None
            or not isinstance(journal_value, str)
        ):
            return None
        journal = Path(journal_value)
        if (
            not journal.is_absolute()
            or journal.parent not in allowed_parents
            or journal.name != f".publication.{transaction_id}.committed"
            or not journal.is_file()
            or journal.read_bytes() != token
        ):
            return None
        return journal
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def _remove(path: Path, *, claim: PublicationClaim | None = None) -> None:
    if not path.exists():
        return
    if path.is_dir():
        if claim is not None:
            require_owned(claim)
        shutil.rmtree(path)
    else:
        if claim is not None:
            require_owned(claim)
        path.unlink()


def _stale_backups(destination: Path) -> tuple[Path, ...]:
    prefix = f".{destination.name}."
    matches: list[Path] = []
    if not destination.parent.is_dir():
        return ()
    for candidate in destination.parent.iterdir():
        name = candidate.name
        if not name.startswith(prefix) or not name.endswith(".bak"):
            continue
        transaction_id = name[len(prefix) : -len(".bak")]
        if _BACKUP_TRANSACTION_ID.fullmatch(transaction_id):
            matches.append(candidate)
    return tuple(sorted(matches, key=lambda path: path.name))


def _cleanup_stale_committed_backups(destinations: tuple[Path, ...]) -> None:
    for destination in destinations:
        backups = _stale_backups(destination)
        if backups and not destination.exists():
            raise PublicationConflictError(
                f"PUBLICATION_RECOVERY_REQUIRED: {destination}"
            )
        for backup in backups:
            _remove(backup)


def claim_publication(
    destinations: tuple[Path, ...], *, overwrite: bool
) -> PublicationClaim:
    resolved = tuple(path.resolve() for path in destinations)
    if len(set(resolved)) != len(resolved):
        raise ValueError("publication destinations must be unique")
    transaction_id = uuid.uuid4().hex
    claims = tuple(_claim_path(path) for path in resolved)
    commit_journal = min(claims, key=lambda path: str(path).casefold()).with_name(
        f".publication.{transaction_id}.committed"
    )
    token = _claim_token(transaction_id, commit_journal)
    acquired: list[Path] = []
    recovered_journals: set[Path] = set()
    claim_parents = {path.parent for path in claims}
    try:
        for claim in sorted(claims, key=lambda path: str(path).casefold()):
            claim.parent.mkdir(parents=True, exist_ok=True)
            try:
                with claim.open("xb") as handle:
                    handle.write(token)
            except FileExistsError as exc:
                previous_token = claim.read_bytes()
                previous_journal = _committed_journal(previous_token, claim_parents)
                if previous_journal is None:
                    raise PublicationConflictError(
                        f"PUBLICATION_IN_PROGRESS: {claim}"
                    ) from exc
                try:
                    if claim.is_file() and claim.read_bytes() == previous_token:
                        claim.unlink()
                    with claim.open("xb") as handle:
                        handle.write(token)
                except OSError as cleanup_exc:
                    raise PublicationConflictError(
                        f"PUBLICATION_COMMITTED_CLEANUP_FAILED: {claim}"
                    ) from cleanup_exc
                recovered_journals.add(previous_journal)
            acquired.append(claim)
        for journal in recovered_journals:
            try:
                _remove(journal)
            except OSError as exc:
                LOGGER.warning(
                    "stale commit journal cleanup failed at %s: %s", journal, exc
                )
        _cleanup_stale_committed_backups(resolved)
        if not overwrite:
            existing = next((path for path in resolved if path.exists()), None)
            if existing is not None:
                raise FileExistsError(f"output already exists: {existing}")
        backups: list[Path | None] = []
        for path in resolved:
            backups.append(
                path.with_name(f".{path.name}.{transaction_id}.bak")
                if overwrite and path.exists()
                else None
            )
        moved: list[tuple[Path, Path]] = []
        try:
            for path, backup in zip(resolved, backups, strict=True):
                if backup is not None:
                    path.replace(backup)
                    moved.append((backup, path))
        except Exception:
            for backup, path in reversed(moved):
                if backup.exists() and not path.exists():
                    backup.replace(path)
            raise
        return PublicationClaim(
            transaction_id,
            token,
            resolved,
            claims,
            tuple(backups),
            commit_journal,
        )
    except Exception:
        for claim in acquired:
            if claim.is_file() and claim.read_bytes() == token:
                claim.unlink()
        raise


def require_owned(claim: PublicationClaim) -> None:
    if not all(
        path.is_file() and path.read_bytes() == claim.token for path in claim.claims
    ):
        raise PublicationOwnershipError(
            f"PUBLICATION_CLAIM_LOST: {claim.transaction_id}"
        )


def rollback_publication(claim: PublicationClaim) -> None:
    require_owned(claim)
    for destination in claim.destinations:
        _remove(destination, claim=claim)
    for backup, destination in zip(claim.backups, claim.destinations, strict=True):
        if backup is not None and backup.exists():
            require_owned(claim)
            backup.replace(destination)
    for path in claim.claims:
        # Other markers have already been released; validate this exact token.
        if not path.is_file() or path.read_bytes() != claim.token:
            raise PublicationOwnershipError(
                f"PUBLICATION_CLAIM_LOST: {claim.transaction_id}"
            )
        path.unlink()


def finalize_publication(
    claim: PublicationClaim,
    *,
    file_payloads: dict[Path, bytes],
    required_directories: tuple[Path, ...],
) -> None:
    require_owned(claim)
    resolved_payloads = {
        path.resolve(): payload for path, payload in file_payloads.items()
    }
    if not set(resolved_payloads).issubset(claim.destinations):
        raise ValueError("file payload target is outside publication claim")
    if any(not path.resolve().is_dir() for path in required_directories):
        rollback_publication(claim)
        raise RuntimeError("ARTIFACT_PUBLICATION_MISSING")
    temporaries: dict[Path, Path] = {}
    journal_temporary = claim.commit_journal.with_name(
        f".{claim.commit_journal.name}.{claim.transaction_id}.tmp"
    )
    try:
        for destination, payload in resolved_payloads.items():
            temporary = destination.with_name(
                f".{destination.name}.{claim.transaction_id}.tmp"
            )
            temporary.write_bytes(payload)
            temporaries[destination] = temporary
        require_owned(claim)
        if any(destination.exists() for destination in resolved_payloads):
            raise FileExistsError("publication target changed while claimed")
        for destination, temporary in temporaries.items():
            require_owned(claim)
            temporary.replace(destination)
        require_owned(claim)
        journal_temporary.write_bytes(claim.token)
        require_owned(claim)
        # The atomic journal replace is the commit point. Everything below is
        # recoverable post-commit cleanup and must not reverse the result.
        journal_temporary.replace(claim.commit_journal)
    except Exception:
        for temporary in temporaries.values():
            _remove(temporary)
        _remove(journal_temporary)
        rollback_publication(claim)
        raise
    for path in claim.claims:
        try:
            if path.is_file() and path.read_bytes() == claim.token:
                path.unlink()
        except OSError as exc:
            LOGGER.warning("committed publication left a claim at %s: %s", path, exc)
    for backup in claim.backups:
        if backup is None:
            continue
        try:
            _remove(backup)
        except OSError as exc:
            LOGGER.warning(
                "committed publication left a cleanup backup at %s: %s", backup, exc
            )
    claims_remain = False
    for path in claim.claims:
        try:
            claims_remain = claims_remain or (
                path.is_file() and path.read_bytes() == claim.token
            )
        except OSError as exc:
            claims_remain = True
            LOGGER.warning("could not inspect committed claim at %s: %s", path, exc)
    if not claims_remain:
        try:
            _remove(claim.commit_journal)
        except OSError as exc:
            LOGGER.warning(
                "committed publication left a journal at %s: %s",
                claim.commit_journal,
                exc,
            )
