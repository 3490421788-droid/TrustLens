"""只读取已绑定到运行证据的附件，并返回通过校验的同一份字节。"""

import hashlib
import stat
from pathlib import Path

from src.demo.replay import (
    _ALLOWED_ARTIFACT_MEDIA,
    ReplayValidationError,
    _safe_artifact_path,
    _validate_artifact_payload,
)
from src.schemas.evidence import Artifact

from .errors import ApiError

MAX_ARTIFACT_BYTES = 32 * 1024 * 1024


def read_artifact(root: Path, artifact: Artifact) -> bytes:
    try:
        relative = _safe_artifact_path(artifact.path)
        if artifact.media_type not in _ALLOWED_ARTIFACT_MEDIA.get(
            relative.suffix.lower(), set()
        ):
            raise ApiError(415, "ARTIFACT_TYPE_INVALID", "unsupported attachment type")
        base = root.resolve()
        path = base
        for part in relative.parts:
            if part.startswith("."):
                raise ValueError("hidden member")
            path = path / part
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(
                info, "st_file_attributes", 0
            ) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
                raise ValueError("linked member")
        path.resolve().relative_to(base)
        if not path.is_file():
            raise ValueError("not a file")
        with path.open("rb") as stream:
            payload = stream.read(MAX_ARTIFACT_BYTES + 1)
        if len(payload) > MAX_ARTIFACT_BYTES:
            raise ApiError(413, "ARTIFACT_TOO_LARGE", "attachment exceeds size limit")
        if hashlib.sha256(payload).hexdigest() != artifact.sha256:
            raise ApiError(
                409, "ARTIFACT_HASH_MISMATCH", "attachment integrity check failed"
            )
        _validate_artifact_payload(payload, artifact.media_type)
        return payload
    except ReplayValidationError as exc:
        raise ApiError(
            409, "ARTIFACT_CONTENT_INVALID", "attachment validation failed"
        ) from exc
    except (OSError, ValueError) as exc:
        raise ApiError(404, "ARTIFACT_NOT_FOUND", "attachment is unavailable") from exc
