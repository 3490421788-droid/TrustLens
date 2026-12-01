"""Run the formal SigLIP/Qwen cross-modal Adapter for one Case and Run."""

from __future__ import annotations

import argparse
import shutil
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def existing_file(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def existing_directory(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"directory does not exist: {path}")
    return path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Emit one schema-valid SigLIP/Qwen cross-modal Evidence."
    )
    parser.add_argument("--case", type=existing_file, required=True)
    parser.add_argument("--run", type=existing_file, required=True)
    parser.add_argument("--case-root", type=existing_directory, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--target-image-id", required=True)
    parser.add_argument("--siglip-model", type=existing_directory, required=True)
    parser.add_argument("--qwen-model", type=existing_directory, required=True)
    parser.add_argument("--candidate-manifest", type=existing_file)
    parser.add_argument(
        "--upstream-evidence", type=existing_file, action="append", default=[]
    )
    parser.add_argument("--evidence-id", required=True)
    parser.add_argument("--claim-id", action="append", default=[])
    parser.add_argument("--created-at", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    return parser


class EvidenceSnapshot(Protocol):
    def model_dump_json(self, *, indent: int) -> str: ...


class PublicationConflictError(RuntimeError):
    pass


class PublicationOwnershipError(RuntimeError):
    pass


@dataclass(frozen=True)
class PublicationClaim:
    transaction_id: str
    token: bytes
    output_claim: Path
    artifact_claim: Path
    output_backup: Path | None
    artifact_backup: Path | None


def _artifact_directory(context: object, case_id: str) -> Path:
    relative = context.artifact_directory(case_id)
    root = context.resolved_output_root
    destination = (root / Path(*relative.parts)).resolve()
    try:
        destination.relative_to(root)
    except ValueError as exc:
        raise ValueError("artifact directory escapes output_root") from exc
    return destination


def _remove_path(path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def _restore_path(backup: Path | None, destination: Path) -> None:
    if backup is None or not backup.exists():
        return
    if destination.exists():
        return
    backup.replace(destination)


def _claim_path(destination: Path) -> Path:
    return destination.with_name(f".{destination.name}.publishing.claim")


def _acquire_claim_file(path: Path, token: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as handle:
            handle.write(token)
    except FileExistsError as exc:
        raise PublicationConflictError(
            f"PUBLICATION_IN_PROGRESS: active claim exists: {path}"
        ) from exc
    except Exception:
        _remove_path(path)
        raise


def _claim_is_owned(claim: PublicationClaim) -> bool:
    return all(
        path.is_file() and path.read_bytes() == claim.token
        for path in (claim.output_claim, claim.artifact_claim)
    )


def _require_claim_owned(claim: PublicationClaim) -> None:
    if not _claim_is_owned(claim):
        raise PublicationOwnershipError(
            f"PUBLICATION_CLAIM_LOST: {claim.transaction_id}"
        )


def _release_claim(claim: PublicationClaim) -> None:
    _require_claim_owned(claim)
    claim.artifact_claim.unlink()
    claim.output_claim.unlink()


def _is_legacy_publishing_marker(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        payload = path.read_bytes()
    except OSError:
        return False
    return payload.startswith(b'{"status":"publishing","transaction_id":"')


def _rollback_publication(
    *,
    claim: PublicationClaim,
    output: Path,
    artifact_directory: Path,
    artifact_published: bool,
    temporary: Path | None = None,
) -> None:
    _require_claim_owned(claim)
    if temporary is not None:
        _remove_path(temporary)
    if artifact_published:
        _remove_path(artifact_directory)
    _restore_path(claim.artifact_backup, artifact_directory)
    _restore_path(claim.output_backup, output)
    _release_claim(claim)


def _claim_publication(
    *,
    output: Path,
    artifact_directory: Path,
    overwrite: bool,
    transaction_id: str,
) -> PublicationClaim:
    output.parent.mkdir(parents=True, exist_ok=True)
    artifact_directory.parent.mkdir(parents=True, exist_ok=True)
    token = (
        f'{{"status":"publishing","transaction_id":"{transaction_id}"}}\n'
    ).encode()
    output_claim = _claim_path(output)
    artifact_claim = _claim_path(artifact_directory)
    if output_claim == artifact_claim:
        raise ValueError("publication targets must use distinct claim paths")
    _acquire_claim_file(output_claim, token)
    try:
        _acquire_claim_file(artifact_claim, token)
    except Exception:
        if output_claim.is_file() and output_claim.read_bytes() == token:
            output_claim.unlink()
        raise
    if _is_legacy_publishing_marker(output):
        artifact_claim.unlink()
        output_claim.unlink()
        raise PublicationConflictError(
            f"PUBLICATION_IN_PROGRESS: legacy marker exists: {output}"
        )
    if not overwrite and output.exists():
        artifact_claim.unlink()
        output_claim.unlink()
        raise FileExistsError(f"output already exists: {output}")
    if not overwrite and artifact_directory.exists():
        artifact_claim.unlink()
        output_claim.unlink()
        raise FileExistsError(
            f"artifact directory already exists: {artifact_directory}"
        )
    output_backup = (
        output.with_name(f".{output.name}.{transaction_id}.bak")
        if overwrite and output.exists()
        else None
    )
    artifact_backup = (
        artifact_directory.with_name(f".{artifact_directory.name}.{transaction_id}.bak")
        if overwrite and artifact_directory.exists()
        else None
    )
    claim = PublicationClaim(
        transaction_id=transaction_id,
        token=token,
        output_claim=output_claim,
        artifact_claim=artifact_claim,
        output_backup=output_backup,
        artifact_backup=artifact_backup,
    )
    try:
        if output_backup is not None:
            output.replace(output_backup)
        if artifact_backup is not None:
            if not artifact_directory.is_dir():
                raise FileExistsError(
                    f"artifact destination is not a directory: {artifact_directory}"
                )
            artifact_directory.replace(artifact_backup)
    except Exception:
        _rollback_publication(
            claim=claim,
            output=output,
            artifact_directory=artifact_directory,
            artifact_published=False,
        )
        raise
    return claim


def _finalize_publication(
    *,
    evidence: EvidenceSnapshot,
    output: Path,
    artifact_directory: Path,
    claim: PublicationClaim,
) -> None:
    temporary = output.with_name(f".{output.name}.{claim.transaction_id}.tmp")
    _require_claim_owned(claim)
    artifact_published = artifact_directory.is_dir()
    if not artifact_published:
        _rollback_publication(
            claim=claim,
            output=output,
            artifact_directory=artifact_directory,
            artifact_published=False,
        )
        raise RuntimeError("ARTIFACT_PUBLICATION_MISSING")
    try:
        temporary.write_text(
            evidence.model_dump_json(indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        _require_claim_owned(claim)
        if output.exists():
            raise FileExistsError(
                f"evidence output changed during publication: {output}"
            )
        temporary.replace(output)
    except Exception:
        _rollback_publication(
            claim=claim,
            output=output,
            artifact_directory=artifact_directory,
            artifact_published=True,
            temporary=temporary,
        )
        raise
    if claim.output_backup is not None:
        _remove_path(claim.output_backup)
    if claim.artifact_backup is not None:
        _remove_path(claim.artifact_backup)
    _release_claim(claim)


def main(argv: list[str] | None = None) -> int:
    from src.adapters import (
        AdapterRunContext,
        CrossModalAdapter,
        QwenCrossModalReviewer,
        SiglipSimilarityBackend,
    )
    from src.schemas import Case, Evidence, Run

    args = build_parser().parse_args(argv)
    case = Case.model_validate_json(args.case.read_text(encoding="utf-8"))
    run = Run.model_validate_json(args.run.read_text(encoding="utf-8"))
    upstream = tuple(
        Evidence.model_validate_json(path.read_text(encoding="utf-8"))
        for path in args.upstream_evidence
    )
    context = AdapterRunContext(
        run=run,
        case_root=args.case_root,
        output_root=args.output_root,
        evidence_id=args.evidence_id,
        created_at=datetime.fromisoformat(args.created_at),
        claim_ids=tuple(args.claim_id),
        allow_artifact_overwrite=False,
    )
    output = args.output.resolve()
    artifact_directory = _artifact_directory(context, case.case_id)
    transaction_id = uuid.uuid4().hex
    claim = _claim_publication(
        output=output,
        artifact_directory=artifact_directory,
        overwrite=args.overwrite,
        transaction_id=transaction_id,
    )
    try:
        if args.candidate_manifest is not None:
            from src.adapters.qwen9b_candidate import Qwen9bCandidateReviewer

            reviewer = Qwen9bCandidateReviewer(args.candidate_manifest)
            if reviewer.spec.model_root.resolve() != args.qwen_model.resolve():
                raise ValueError("CANDIDATE_MODEL_PATH_MISMATCH")
        else:
            reviewer = QwenCrossModalReviewer(args.qwen_model)
        evidence = CrossModalAdapter(
            SiglipSimilarityBackend(args.siglip_model),
            reviewer,
        ).analyze(
            case,
            context,
            target_image_id=args.target_image_id,
            upstream_evidence=upstream,
        )[0]
    except Exception:
        _rollback_publication(
            claim=claim,
            output=output,
            artifact_directory=artifact_directory,
            artifact_published=False,
        )
        raise
    _finalize_publication(
        evidence=evidence,
        output=output,
        artifact_directory=artifact_directory,
        claim=claim,
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
