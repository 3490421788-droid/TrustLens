"""Fail-closed, read-only access to one frozen real-run handoff directory."""

from __future__ import annotations

import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, TypeGuard

from PIL import Image, UnidentifiedImageError

from src.schemas import Evidence, Report, Run
from src.schemas.references import (
    validate_report_references,
    validate_run_evidence_references,
)

from .repository_audit import PROTECTED_SUFFIXES
from .snapshot_audit import _sensitive_findings

_HEX_SHA256 = frozenset("0123456789abcdef")
_HANDOFF_FILES = {"README.txt", "manifest.json", "snapshot.json"}
_MANIFEST_KEYS = {
    "schema_version",
    "run_id",
    "case_id",
    "snapshot_sha256",
    "artifact_count",
    "artifacts",
    "contains_model_weights",
    "git_distribution_allowed",
}
_ARTIFACT_KEYS = {"path", "bytes", "sha256"}
_SNAPSHOT_KEYS = {"schema_version", "case_id", "run", "evidence", "report"}
_PROTECTED_SUFFIXES = PROTECTED_SUFFIXES | {".gguf", ".pb"}
_ALLOWED_ARTIFACT_MEDIA = {
    ".json": {"application/json"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".webp": {"image/webp"},
    ".svg": {"image/svg+xml"},
}
_IMAGE_FORMATS = {
    "image/png": "PNG",
    "image/jpeg": "JPEG",
    "image/webp": "WEBP",
}
_SVG_FORBIDDEN = re.compile(rb"<!DOCTYPE|<!ENTITY", re.IGNORECASE)
_SVG_ACTIVE_TAGS = {"script", "foreignobject"}
_MAX_IMAGE_PIXELS = 40_000_000


class ReplayValidationError(ValueError):
    """A frozen replay source failed a stable integrity or privacy gate."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _load_object(path: Path, code: str) -> tuple[bytes, dict[str, Any]]:
    try:
        payload = path.read_bytes()
        value = json.loads(payload.decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReplayValidationError(code) from exc
    if not isinstance(value, dict):
        raise ReplayValidationError(code)
    return payload, value


def _safe_artifact_path(value: object) -> PurePosixPath:
    if not isinstance(value, str) or "\\" in value or ":" in value:
        raise ReplayValidationError("REPLAY_ARTIFACT_PATH_INVALID")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or not path.parts
        or path.parts[0] != "artifacts"
        or ".." in path.parts
        or path.suffix.lower() in _PROTECTED_SUFFIXES
    ):
        raise ReplayValidationError("REPLAY_ARTIFACT_PATH_INVALID")
    return path


def _valid_sha256(value: object) -> TypeGuard[str]:
    return (
        isinstance(value, str) and len(value) == 64 and set(value).issubset(_HEX_SHA256)
    )


def _validate_artifact_payload(payload: bytes, media_type: str) -> None:
    """Reject mislabeled, private, or active content before it can be replayed."""

    try:
        if media_type == "application/json":
            value = json.loads(payload.decode("utf-8-sig"))
            if _sensitive_findings(value):
                raise ReplayValidationError("REPLAY_ARTIFACT_PRIVACY_CHECK_FAILED")
            return
        if media_type in _IMAGE_FORMATS:
            with Image.open(io.BytesIO(payload)) as image:
                if image.format != _IMAGE_FORMATS[media_type]:
                    raise ReplayValidationError("REPLAY_ARTIFACT_CONTENT_INVALID")
                if image.width * image.height > _MAX_IMAGE_PIXELS:
                    raise ReplayValidationError("REPLAY_ARTIFACT_CONTENT_INVALID")
                image.verify()
            return
        if media_type == "image/svg+xml":
            if _SVG_FORBIDDEN.search(payload):
                raise ReplayValidationError("REPLAY_ARTIFACT_CONTENT_INVALID")
            root = ET.fromstring(payload)
            for element in root.iter():
                tag = element.tag.rsplit("}", 1)[-1].casefold()
                if tag in _SVG_ACTIVE_TAGS:
                    raise ReplayValidationError("REPLAY_ARTIFACT_CONTENT_INVALID")
                for name, value in element.attrib.items():
                    local_name = name.rsplit("}", 1)[-1].casefold()
                    if local_name.startswith("on") or (
                        local_name == "href" and not value.startswith("#")
                    ):
                        raise ReplayValidationError("REPLAY_ARTIFACT_CONTENT_INVALID")
            return
    except ReplayValidationError:
        raise
    except (
        ET.ParseError,
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        UnidentifiedImageError,
    ) as exc:
        raise ReplayValidationError("REPLAY_ARTIFACT_CONTENT_INVALID") from exc
    raise ReplayValidationError("REPLAY_ARTIFACT_TYPE_INVALID")


@dataclass(frozen=True)
class ReplayArtifact:
    evidence_id: str
    artifact_id: str
    relative_path: PurePosixPath
    path: Path
    sha256: str
    size: int
    media_type: str


@dataclass(frozen=True)
class VerifiedReplay:
    """Parsed contracts plus immutable facts used to recheck every read."""

    root: Path
    manifest_bytes: bytes
    readme_bytes: bytes
    snapshot_bytes: bytes
    run: Run
    evidence: tuple[Evidence, ...]
    report: Report
    artifacts: dict[tuple[str, str], ReplayArtifact]
    expected_files: frozenset[str]

    @classmethod
    def load(cls, root: Path) -> VerifiedReplay:
        resolved = root.resolve()
        if not resolved.is_dir():
            raise ReplayValidationError("REPLAY_SOURCE_NOT_FOUND")
        manifest_bytes, manifest = _load_object(
            resolved / "manifest.json", "REPLAY_MANIFEST_INVALID"
        )
        if set(manifest) != _MANIFEST_KEYS or manifest.get("schema_version") != (
            "int_m2_private_run_handoff_1.0"
        ):
            raise ReplayValidationError("REPLAY_MANIFEST_INVALID")
        if (
            manifest.get("contains_model_weights") is not False
            or manifest.get("git_distribution_allowed") is not False
        ):
            raise ReplayValidationError("REPLAY_MANIFEST_POLICY_INVALID")
        rows = manifest.get("artifacts")
        if not isinstance(rows, list) or manifest.get("artifact_count") != len(rows):
            raise ReplayValidationError("REPLAY_MANIFEST_INVALID")

        manifest_artifacts: dict[PurePosixPath, tuple[int, str]] = {}
        for row in rows:
            if not isinstance(row, dict) or set(row) != _ARTIFACT_KEYS:
                raise ReplayValidationError("REPLAY_MANIFEST_INVALID")
            relative = _safe_artifact_path(row.get("path"))
            size = row.get("bytes")
            sha256 = row.get("sha256")
            if (
                isinstance(size, bool)
                or not isinstance(size, int)
                or size <= 0
                or not _valid_sha256(sha256)
                or relative in manifest_artifacts
            ):
                raise ReplayValidationError("REPLAY_MANIFEST_INVALID")
            manifest_artifacts[relative] = (size, sha256)

        snapshot_bytes, snapshot = _load_object(
            resolved / "snapshot.json", "REPLAY_SNAPSHOT_INVALID"
        )
        if set(snapshot) != _SNAPSHOT_KEYS:
            raise ReplayValidationError("REPLAY_SNAPSHOT_INVALID")
        expected_snapshot_hash = manifest.get("snapshot_sha256")
        if (
            not _valid_sha256(expected_snapshot_hash)
            or hashlib.sha256(snapshot_bytes).hexdigest() != expected_snapshot_hash
        ):
            raise ReplayValidationError("REPLAY_SNAPSHOT_HASH_MISMATCH")

        try:
            run = Run.model_validate(snapshot.get("run"))
            evidence = tuple(
                Evidence.model_validate(item) for item in snapshot.get("evidence", [])
            )
            report = Report.model_validate(snapshot.get("report"))
            validate_run_evidence_references(run, evidence)
            validate_report_references(report, evidence)
        except (TypeError, ValueError) as exc:
            raise ReplayValidationError("REPLAY_CONTRACT_INVALID") from exc
        case_id = snapshot.get("case_id")
        if (
            case_id != run.case_id
            or case_id != report.case_id
            or manifest.get("case_id") != case_id
            or manifest.get("run_id") != run.run_id
            or report.run_id != run.run_id
            or run.report_id != report.report_id
        ):
            raise ReplayValidationError("REPLAY_ID_CONFLICT")
        # 仅兼容不适用的 Face 跳过及其依赖；失败、回退和其他跳过仍拒绝。
        face_skipped = any(
            module.module_name == "mediapipe_face"
            and module.status.value == "skipped"
            and module.failure_code
            in {"FACE_PAIR_NOT_APPLICABLE", "FACE_PAIR_REQUIRED"}
            and module.retry_count == 0
            and module.started_at is None
            and not module.fallback_used
            and not module.is_precomputed
            for module in run.modules
        ) and not any(
            item.producer.method == "mediapipe_alignment_v1" for item in evidence
        )

        def allowed_module(module: Any) -> bool:
            if module.fallback_used:
                return False
            if module.status.value == "completed":
                return True
            return bool(
                face_skipped
                and module.status.value == "skipped"
                and module.retry_count == 0
                and module.started_at is None
                and not module.is_precomputed
                and (
                    module.module_name == "mediapipe_face"
                    or (
                        module.module_name == "cross_modal"
                        and module.failure_code == "UPSTREAM_FACE_UNAVAILABLE"
                    )
                )
            )

        if (
            run.runtime_profile.value != "local_fallback"
            or run.status.value != "completed"
            or not any(module.status.value == "completed" for module in run.modules)
            or any(not allowed_module(module) for module in run.modules)
            or any(item.producer.role == "demo_fixture" for item in evidence)
        ):
            raise ReplayValidationError("REPLAY_NOT_REAL_COMPLETED_RUN")
        if _sensitive_findings(snapshot):
            raise ReplayValidationError("REPLAY_PRIVACY_CHECK_FAILED")

        artifacts: dict[tuple[str, str], ReplayArtifact] = {}
        referenced_paths: dict[PurePosixPath, tuple[str, str]] = {}
        for item in evidence:
            for artifact in item.provenance.artifacts:
                relative = _safe_artifact_path(artifact.path)
                specification = manifest_artifacts.get(relative)
                if specification is None or specification[1] != artifact.sha256:
                    raise ReplayValidationError("REPLAY_ARTIFACT_MANIFEST_CONFLICT")
                key = (item.evidence_id, artifact.artifact_id)
                if key in artifacts or relative in referenced_paths:
                    raise ReplayValidationError("REPLAY_ARTIFACT_ID_CONFLICT")
                path = (resolved / "runtime").joinpath(*relative.parts).resolve()
                try:
                    path.relative_to((resolved / "runtime").resolve())
                except ValueError as exc:
                    raise ReplayValidationError("REPLAY_ARTIFACT_PATH_INVALID") from exc
                if artifact.media_type not in _ALLOWED_ARTIFACT_MEDIA.get(
                    relative.suffix.lower(), set()
                ):
                    raise ReplayValidationError("REPLAY_ARTIFACT_TYPE_INVALID")
                artifacts[key] = ReplayArtifact(
                    item.evidence_id,
                    artifact.artifact_id,
                    relative,
                    path,
                    specification[1],
                    specification[0],
                    artifact.media_type,
                )
                referenced_paths[relative] = key
        if set(referenced_paths) != set(manifest_artifacts):
            raise ReplayValidationError("REPLAY_ARTIFACT_SET_MISMATCH")

        try:
            readme_bytes = (resolved / "README.txt").read_bytes()
        except OSError as exc:
            raise ReplayValidationError("REPLAY_MEMBER_SET_MISMATCH") from exc
        expected_files = frozenset(
            _HANDOFF_FILES
            | {f"runtime/{relative.as_posix()}" for relative in manifest_artifacts}
        )
        replay = cls(
            resolved,
            manifest_bytes,
            readme_bytes,
            snapshot_bytes,
            run,
            evidence,
            report,
            artifacts,
            expected_files,
        )
        replay.verify_integrity()
        return replay

    def verify_integrity(self) -> None:
        """Detect source changes after startup before returning any replay data."""

        try:
            members = tuple(self.root.rglob("*"))
            if any(path.is_symlink() for path in members):
                raise ReplayValidationError("REPLAY_MEMBER_LINK_FORBIDDEN")
            actual_files = frozenset(
                path.relative_to(self.root).as_posix()
                for path in members
                if path.is_file()
            )
            if actual_files != self.expected_files:
                raise ReplayValidationError("REPLAY_MEMBER_SET_MISMATCH")
            fixed_payloads = {
                "manifest.json": self.manifest_bytes,
                "README.txt": self.readme_bytes,
                "snapshot.json": self.snapshot_bytes,
            }
            for name, expected in fixed_payloads.items():
                if (self.root / name).read_bytes() != expected:
                    raise ReplayValidationError("REPLAY_SOURCE_CHANGED")
            for artifact in self.artifacts.values():
                self._read_verified_artifact(artifact)
        except ReplayValidationError:
            raise
        except OSError as exc:
            raise ReplayValidationError("REPLAY_SOURCE_CHANGED") from exc

    def summary(self) -> dict[str, Any]:
        return {
            "run_id": self.run.run_id,
            "case_id": self.run.case_id,
            "created_at": self.run.created_at.isoformat(),
            "finished_at": (
                self.run.finished_at.isoformat()
                if self.run.finished_at is not None
                else None
            ),
            "duration_ms": self.run.duration_ms,
            "module_count": len(self.run.modules),
            "evidence_count": len(self.evidence),
            "artifact_count": len(self.artifacts),
            "snapshot_sha256": hashlib.sha256(self.snapshot_bytes).hexdigest(),
            "label": "预跑真实快照，不是现场推理",
        }

    def payload(self) -> dict[str, Any]:
        self.verify_integrity()
        return {
            "label": "预跑真实快照，不是现场推理",
            "run": self.run,
            "evidence": self.evidence,
            "report": self.report,
        }

    def _read_verified_artifact(self, artifact: ReplayArtifact) -> bytes:
        try:
            payload = artifact.path.read_bytes()
        except OSError as exc:
            raise ReplayValidationError("REPLAY_SOURCE_CHANGED") from exc
        if (
            len(payload) != artifact.size
            or hashlib.sha256(payload).hexdigest() != artifact.sha256
        ):
            raise ReplayValidationError("REPLAY_ARTIFACT_HASH_MISMATCH")
        _validate_artifact_payload(payload, artifact.media_type)
        return payload

    def artifact_payload(
        self, evidence_id: str, artifact_id: str
    ) -> tuple[ReplayArtifact, bytes]:
        """Return the same immutable bytes that passed the final hash/content check."""

        self.verify_integrity()
        try:
            artifact = self.artifacts[(evidence_id, artifact_id)]
        except KeyError as exc:
            raise ReplayValidationError("REPLAY_ARTIFACT_NOT_FOUND") from exc
        return artifact, self._read_verified_artifact(artifact)


@dataclass(frozen=True)
class ReplayCatalog:
    replay: VerifiedReplay | None
    error_code: str | None = None

    @classmethod
    def from_root(cls, root: Path | None) -> ReplayCatalog:
        if root is None:
            return cls(None)
        try:
            return cls(VerifiedReplay.load(root))
        except ReplayValidationError as exc:
            return cls(None, exc.code)

    def require_replay(self, run_id: str | None = None) -> VerifiedReplay:
        if self.error_code is not None:
            raise ReplayValidationError(self.error_code)
        if self.replay is None or (
            run_id is not None and self.replay.run.run_id != run_id
        ):
            raise ReplayValidationError("REPLAY_NOT_FOUND")
        return self.replay
