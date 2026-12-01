"""Serve only declared Case inputs; never expose the data directory wholesale."""

from __future__ import annotations

import hashlib
import mimetypes
import stat
from pathlib import Path, PurePosixPath

from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from src.schemas import Case
from src.schemas.common import is_safe_identifier


class DatasetFiles(StaticFiles):
    """A Case JSON and its hash-bound images are the public dataset surface."""

    def _read_public(self, path: str) -> tuple[bytes, str]:
        parts = PurePosixPath(path.replace("\\", "/")).parts
        if (
            len(parts) < 2
            or not is_safe_identifier(parts[0])
            or any(part.startswith(".") or ":" in part for part in parts)
        ):
            raise ValueError("not a public Case member")
        root = Path(str(self.directory)).resolve()

        def member(relative: tuple[str, ...]) -> Path:
            current = root
            for part in relative:
                current = current / part
                info = current.lstat()
                if stat.S_ISLNK(info.st_mode) or (
                    getattr(info, "st_file_attributes", 0)
                    & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
                ):
                    raise ValueError("linked member")
            if not current.resolve().is_relative_to(root):
                raise ValueError("member outside data root")
            return current

        case_path = member((parts[0], "case.json"))
        if case_path.stat().st_size > 1024 * 1024:
            raise ValueError("Case exceeds public metadata limit")
        case_bytes = case_path.read_bytes()
        case = Case.model_validate_json(case_bytes)
        if case.case_id != parts[0]:
            raise ValueError("Case identity mismatch")
        if parts[1:] == ("case.json",):
            return case_bytes, "application/json"
        relative = "/".join(parts[1:])
        image = next((item for item in case.post.images if item.path == relative), None)
        if image is None:
            raise ValueError("undeclared member")
        image_path = member(parts)
        payload = image_path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != image.sha256:
            raise ValueError("image identity mismatch")
        media_type = mimetypes.guess_type(image_path.name)[0]
        if media_type not in {"image/png", "image/jpeg", "image/webp"}:
            raise ValueError("unsupported public image type")
        return payload, media_type

    async def get_response(self, path: str, scope: Scope) -> Response:
        if scope["method"] not in {"GET", "HEAD"}:
            raise HTTPException(405)
        try:
            payload, media_type = await run_in_threadpool(self._read_public, path)
        except (OSError, ValueError, ValidationError):
            raise HTTPException(404) from None
        return Response(
            content=payload if scope["method"] == "GET" else b"",
            media_type=media_type,
            headers={
                "Content-Length": str(len(payload)),
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "sandbox",
            },
        )
