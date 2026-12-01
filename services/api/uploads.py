"""不可信 Case 文件上传的校验、暂存和原子发布。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import shutil
import stat
import tempfile
import unicodedata
import uuid
import warnings
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from fastapi import UploadFile
from PIL import ExifTags, Image, UnidentifiedImageError
from pydantic import ValidationError

from src.schemas import Case

from .config import ApiSettings

LOGGER = logging.getLogger(__name__)

CHUNK_SIZE = 1024 * 1024
CLAIM_FILENAME = ".trustlens-upload-claim.json"
CLAIM_ROOT_NAME = ".trustlens-upload-claims"
CLAIM_STATUS_PUBLISHING = "publishing"
CLAIM_STATUS_ROLLBACK_PENDING = "rollback_pending"
CLAIM_STATUS_CLEANUP_PENDING = "cleanup_pending"
CLAIM_STATUS_COMMIT_UNKNOWN = "commit_unknown"
CLAIM_STATUSES = frozenset(
    {
        CLAIM_STATUS_PUBLISHING,
        CLAIM_STATUS_ROLLBACK_PENDING,
        CLAIM_STATUS_CLEANUP_PENDING,
        CLAIM_STATUS_COMMIT_UNKNOWN,
    }
)
MANIFEST_FILENAME = "upload_manifest.json"
CASE_FILENAME = "case.json"
WINDOWS_REPARSE_POINT = 0x400
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{index}" for index in range(1, 10)),
    *(f"LPT{index}" for index in range(1, 10)),
}
ALLOWED_IMAGE_EXTENSIONS = {
    "JPEG": {".jpg", ".jpeg"},
    "PNG": {".png"},
    "WEBP": {".webp"},
}
SENSITIVE_EXIF_TAGS = {
    270,
    315,
    316,
    33432,
    34853,
    37500,
    37510,
    40091,
    40092,
    40093,
    40094,
    40095,
    42032,
    42033,
    42037,
}


class UploadError(ValueError):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ImageInspection:
    path: str
    sha256: str
    byte_size: int
    image_format: str
    width: int
    height: int

    def as_manifest_entry(self) -> dict[str, int | str]:
        return {
            "path": self.path,
            "sha256": self.sha256,
            "byte_size": self.byte_size,
            "format": self.image_format,
            "width": self.width,
            "height": self.height,
        }


@dataclass
class CaseUploadTransaction:
    case: Case
    data_root: Path
    working_root: Path
    payload_root: Path
    final_root: Path
    claim_path: Path
    token: str
    expected_hashes: dict[str, str]
    expected_directories: frozenset[str]
    published: bool = False

    @classmethod
    async def prepare(
        cls,
        settings: ApiSettings,
        files: list[UploadFile],
        case_json: str | None,
    ) -> CaseUploadTransaction:
        data_root = _prepare_data_root(settings.data_root)
        working_root = Path(tempfile.mkdtemp(prefix=".upload-", dir=data_root))
        payload_root = working_root / "payload"
        payload_root.mkdir()
        try:
            if not files:
                raise UploadError(
                    400, "UPLOAD_MODE_INVALID", "at least one file is required"
                )
            if len(files) > settings.upload_max_files:
                raise UploadError(
                    413,
                    "UPLOAD_LIMIT_EXCEEDED",
                    "upload contains too many files",
                )

            if case_json is None:
                case, mode = await _prepare_archive_mode(
                    settings,
                    files,
                    working_root,
                    payload_root,
                )
            else:
                case, mode = await _prepare_direct_mode(
                    settings,
                    files,
                    case_json,
                    payload_root,
                )

            final_root = _resolve_case_target(data_root, case.case_id)
            claim_root = _prepare_claim_root(data_root)
            _recover_pending_storage(data_root, claim_root, case.case_id)
            if final_root.exists() or final_root.is_symlink():
                raise UploadError(
                    409,
                    "CASE_STORAGE_ALREADY_EXISTS",
                    f"storage for case {case.case_id} already exists",
                )

            inspections = await asyncio.to_thread(
                _validate_case_payload,
                settings,
                payload_root,
                case,
            )
            _write_manifest(payload_root, case, mode, inspections)
            expected_hashes, expected_directories = _snapshot_payload(
                payload_root,
                case,
            )
            token = uuid.uuid4().hex
            claim_path = _claim_directory(claim_root, case.case_id)
            _create_claim(claim_path, case.case_id, token)
            return cls(
                case=case,
                data_root=data_root,
                working_root=working_root,
                payload_root=payload_root,
                final_root=final_root,
                claim_path=claim_path,
                token=token,
                expected_hashes=expected_hashes,
                expected_directories=frozenset(expected_directories),
            )
        except Exception:
            await asyncio.to_thread(shutil.rmtree, working_root, ignore_errors=True)
            raise

    def publish(self) -> None:
        if self.published:
            raise UploadError(
                409,
                "UPLOAD_TRANSACTION_INVALID",
                "upload transaction was already published",
            )
        self.verify_integrity(self.payload_root)
        if self.final_root.exists() or self.final_root.is_symlink():
            raise UploadError(
                409,
                "CASE_STORAGE_ALREADY_EXISTS",
                f"storage for case {self.case.case_id} already exists",
            )
        try:
            self.payload_root.rename(self.final_root)
        except FileExistsError as exc:
            raise UploadError(
                409,
                "CASE_STORAGE_ALREADY_EXISTS",
                f"storage for case {self.case.case_id} already exists",
            ) from exc
        except OSError as exc:
            raise UploadError(
                500,
                "UPLOAD_PUBLICATION_FAILED",
                "case files could not be published",
            ) from exc
        self.published = True
        self.verify_integrity(self.final_root)

    def verify_integrity(self, root: Path) -> None:
        actual_hashes, actual_directories = _snapshot_files(root)
        if actual_directories != self.expected_directories:
            raise UploadError(
                409,
                "UPLOAD_INTEGRITY_MISMATCH",
                "published directory set changed during upload",
            )
        if actual_hashes != self.expected_hashes:
            raise UploadError(
                409,
                "UPLOAD_INTEGRITY_MISMATCH",
                "published file bytes changed during upload",
            )

    def mark_commit_unknown(self) -> None:
        if not _transition_claim(
            self.claim_path,
            self.case.case_id,
            self.token,
            CLAIM_STATUS_PUBLISHING,
            CLAIM_STATUS_COMMIT_UNKNOWN,
        ):
            LOGGER.error(
                "cannot persist commit-unknown state for case %s",
                self.case.case_id,
            )

    def rollback(self) -> bool:
        cleanup_succeeded = True
        owns_claim = _claim_matches(
            self.claim_path,
            self.case.case_id,
            self.token,
            {CLAIM_STATUS_PUBLISHING},
        )
        if not owns_claim:
            LOGGER.warning(
                "upload rollback claim ownership changed for case %s",
                self.case.case_id,
            )
            cleanup_succeeded = False
        elif not _transition_claim(
            self.claim_path,
            self.case.case_id,
            self.token,
            CLAIM_STATUS_PUBLISHING,
            CLAIM_STATUS_ROLLBACK_PENDING,
        ):
            cleanup_succeeded = False
        elif self.published:
            if _is_reparse_point(self.final_root):
                cleanup_succeeded = False
            else:
                try:
                    shutil.rmtree(self.final_root)
                except OSError:
                    cleanup_succeeded = False
            if self.final_root.exists():
                cleanup_succeeded = False
            else:
                cleanup_succeeded = (
                    _remove_owned_claim(
                        self.claim_path,
                        self.case.case_id,
                        self.token,
                        {CLAIM_STATUS_ROLLBACK_PENDING},
                    )
                    and cleanup_succeeded
                )
        else:
            cleanup_succeeded = (
                _remove_owned_claim(
                    self.claim_path,
                    self.case.case_id,
                    self.token,
                    {CLAIM_STATUS_ROLLBACK_PENDING},
                )
                and cleanup_succeeded
            )
        try:
            shutil.rmtree(self.working_root)
        except OSError:
            cleanup_succeeded = False
        return cleanup_succeeded

    def finalize(self) -> None:
        if self.published:
            if _claim_matches(
                self.claim_path,
                self.case.case_id,
                self.token,
                {CLAIM_STATUS_PUBLISHING},
            ):
                if not _remove_owned_claim(
                    self.claim_path,
                    self.case.case_id,
                    self.token,
                    {CLAIM_STATUS_PUBLISHING},
                ):
                    LOGGER.warning(
                        "committed upload claim cleanup failed for case %s",
                        self.case.case_id,
                    )
            else:
                LOGGER.warning(
                    "committed upload claim ownership changed for case %s",
                    self.case.case_id,
                )
        try:
            shutil.rmtree(self.working_root)
        except OSError:
            LOGGER.warning(
                "committed upload temporary cleanup failed for case %s",
                self.case.case_id,
            )


def _prepare_data_root(configured_root: Path) -> Path:
    configured_root.mkdir(parents=True, exist_ok=True)
    if _is_reparse_point(configured_root):
        raise UploadError(
            500,
            "UPLOAD_STORAGE_UNSAFE",
            "configured data root must not be a link or reparse point",
        )
    resolved_root = configured_root.resolve(strict=True)
    if configured_root.absolute() != resolved_root:
        raise UploadError(
            500,
            "UPLOAD_STORAGE_UNSAFE",
            "configured data root must not traverse a link",
        )
    return resolved_root


def _is_reparse_point(path: Path) -> bool:
    try:
        stat_result = path.lstat()
    except OSError:
        return False
    attributes = getattr(stat_result, "st_file_attributes", 0)
    return path.is_symlink() or bool(attributes & WINDOWS_REPARSE_POINT)


def _resolve_case_target(data_root: Path, case_id: str) -> Path:
    target = data_root / case_id
    if target.parent.resolve(strict=True) != data_root:
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "case storage path is unsafe")
    return target


def _prepare_claim_root(data_root: Path) -> Path:
    claim_root = data_root.parent / CLAIM_ROOT_NAME
    claim_root.mkdir(parents=True, exist_ok=True)
    resolved = claim_root.resolve(strict=True)
    if _is_reparse_point(claim_root) or claim_root.absolute() != resolved:
        raise UploadError(
            500,
            "UPLOAD_STORAGE_UNSAFE",
            "upload claim root must not traverse a link",
        )
    return resolved


def _recover_pending_storage(
    data_root: Path,
    claim_root: Path,
    case_id: str,
) -> None:
    claim_path = _claim_directory(claim_root, case_id)
    claim_state = _read_claim_state(claim_path, case_id)
    if claim_state is None:
        return
    status_name, token = claim_state
    if status_name not in {
        CLAIM_STATUS_ROLLBACK_PENDING,
        CLAIM_STATUS_CLEANUP_PENDING,
    }:
        return
    if status_name == CLAIM_STATUS_ROLLBACK_PENDING and not _transition_claim(
        claim_path,
        case_id,
        token,
        CLAIM_STATUS_ROLLBACK_PENDING,
        CLAIM_STATUS_CLEANUP_PENDING,
    ):
        raise UploadError(
            500,
            "UPLOAD_CLEANUP_PENDING",
            f"rollback cleanup ownership changed for case {case_id}",
        )
    target = _resolve_case_target(data_root, case_id)
    if target.exists():
        if _is_reparse_point(target):
            raise UploadError(
                500,
                "UPLOAD_CLEANUP_PENDING",
                f"rollback cleanup is pending for case {case_id}",
            )
        try:
            shutil.rmtree(target)
        except OSError as exc:
            raise UploadError(
                500,
                "UPLOAD_CLEANUP_PENDING",
                f"rollback cleanup is pending for case {case_id}",
            ) from exc
        if target.exists():
            raise UploadError(
                500,
                "UPLOAD_CLEANUP_PENDING",
                f"rollback cleanup is pending for case {case_id}",
            )
    if not _remove_owned_claim(
        claim_path,
        case_id,
        token,
        {CLAIM_STATUS_CLEANUP_PENDING},
    ):
        raise UploadError(
            500,
            "UPLOAD_CLEANUP_PENDING",
            f"rollback cleanup is pending for case {case_id}",
        )


def _snapshot_payload(
    payload_root: Path,
    case: Case,
) -> tuple[dict[str, str], set[str]]:
    expected_paths = {CASE_FILENAME, MANIFEST_FILENAME}
    expected_paths.update(image.path for image in case.post.images)
    hashes, directories = _snapshot_files(payload_root)
    expected_directories = {
        parent.as_posix()
        for relative_path in expected_paths
        for parent in PurePosixPath(relative_path).parents
        if parent != PurePosixPath(".")
    }
    if set(hashes) != expected_paths or directories != expected_directories:
        raise UploadError(
            409,
            "UPLOAD_INTEGRITY_MISMATCH",
            "prepared upload file set changed before publication",
        )
    return hashes, expected_directories


def _snapshot_files(root: Path) -> tuple[dict[str, str], set[str]]:
    if not root.is_dir() or _is_reparse_point(root):
        raise UploadError(409, "UPLOAD_INTEGRITY_MISMATCH", "upload root is unsafe")
    hashes: dict[str, str] = {}
    directories: set[str] = set()
    for path in root.rglob("*"):
        if _is_reparse_point(path):
            raise UploadError(409, "UPLOAD_INTEGRITY_MISMATCH", "upload path is unsafe")
        relative_path = path.relative_to(root).as_posix()
        if path.is_dir():
            directories.add(relative_path)
            continue
        if not path.is_file():
            raise UploadError(409, "UPLOAD_INTEGRITY_MISMATCH", "upload path is unsafe")
        hashes[relative_path] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes, directories


async def _prepare_archive_mode(
    settings: ApiSettings,
    files: list[UploadFile],
    working_root: Path,
    payload_root: Path,
) -> tuple[Case, str]:
    if len(files) != 1:
        raise UploadError(
            400,
            "UPLOAD_MODE_INVALID",
            "archive mode accepts exactly one ZIP file",
        )
    filename = files[0].filename or ""
    if Path(filename).suffix.lower() != ".zip":
        raise UploadError(
            400,
            "UPLOAD_MODE_INVALID",
            "case_json is required when uploading images directly",
        )
    archive_path = working_root / "incoming.zip"
    await _save_upload(
        files[0],
        archive_path,
        settings.upload_max_total_bytes,
    )
    if not zipfile.is_zipfile(archive_path):
        raise UploadError(415, "UPLOAD_TYPE_MISMATCH", "uploaded ZIP is invalid")
    await asyncio.to_thread(_extract_archive, settings, archive_path, payload_root)
    case_path = payload_root / CASE_FILENAME
    if not case_path.is_file():
        raise UploadError(
            422,
            "CASE_INVALID",
            "archive must contain case.json at its root",
        )
    return _parse_case_bytes(settings, case_path.read_bytes()), "archive"


async def _prepare_direct_mode(
    settings: ApiSettings,
    files: list[UploadFile],
    case_json: str,
    payload_root: Path,
) -> tuple[Case, str]:
    case_payload = case_json.encode("utf-8")
    case = _parse_case_bytes(settings, case_payload)
    names: list[str] = []
    canonical_names: set[str] = set()
    for upload in files:
        name = upload.filename or ""
        safe_path = _validate_relative_path(name, allow_nested=False)
        canonical = _canonical_path(safe_path)
        if canonical in canonical_names:
            raise UploadError(400, "UPLOAD_PATH_UNSAFE", "duplicate upload filename")
        canonical_names.add(canonical)
        names.append(safe_path)
        if Path(name).suffix.lower() == ".zip":
            raise UploadError(
                400,
                "UPLOAD_MODE_INVALID",
                "ZIP and direct image modes cannot be mixed",
            )

    expected_paths = {image.path for image in case.post.images}
    if any(PurePosixPath(path).parent != PurePosixPath(".") for path in expected_paths):
        raise UploadError(
            422,
            "UPLOAD_FILE_SET_MISMATCH",
            "direct image paths must use filenames without directories",
        )
    if set(names) != expected_paths:
        raise UploadError(
            422,
            "UPLOAD_FILE_SET_MISMATCH",
            "uploaded images do not match case image paths",
        )

    total_bytes = 0
    for upload, name in zip(files, names, strict=True):
        remaining = settings.upload_max_total_bytes - total_bytes
        written = await _save_upload(
            upload,
            payload_root / name,
            min(settings.upload_max_file_bytes, remaining),
        )
        total_bytes += written
    _write_json(payload_root / CASE_FILENAME, case.model_dump(mode="json"))
    return case, "direct_images"


async def _save_upload(upload: UploadFile, destination: Path, limit: int) -> int:
    if limit <= 0:
        raise UploadError(413, "UPLOAD_LIMIT_EXCEEDED", "upload is too large")
    destination.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with destination.open("xb") as output:
        while chunk := await upload.read(CHUNK_SIZE):
            written += len(chunk)
            if written > limit:
                raise UploadError(413, "UPLOAD_LIMIT_EXCEEDED", "upload is too large")
            output.write(chunk)
    return written


def _extract_archive(
    settings: ApiSettings,
    archive_path: Path,
    payload_root: Path,
) -> None:
    try:
        with zipfile.ZipFile(archive_path) as archive:
            entries = _validate_archive_entries(settings, archive.infolist())
            for info, relative_path in entries:
                destination = payload_root.joinpath(*relative_path.parts)
                if info.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                actual_size = 0
                with archive.open(info) as source, destination.open("xb") as output:
                    while chunk := source.read(CHUNK_SIZE):
                        actual_size += len(chunk)
                        if actual_size > info.file_size:
                            raise UploadError(
                                422,
                                "UPLOAD_ARCHIVE_INVALID",
                                "archive member size does not match metadata",
                            )
                        output.write(chunk)
                if actual_size != info.file_size:
                    raise UploadError(
                        422,
                        "UPLOAD_ARCHIVE_INVALID",
                        "archive member size does not match metadata",
                    )
    except UploadError:
        raise
    except (OSError, RuntimeError, zipfile.BadZipFile, NotImplementedError) as exc:
        raise UploadError(
            422,
            "UPLOAD_ARCHIVE_INVALID",
            "archive could not be safely extracted",
        ) from exc


def _validate_archive_entries(
    settings: ApiSettings,
    infos: list[zipfile.ZipInfo],
) -> list[tuple[zipfile.ZipInfo, PurePosixPath]]:
    if not infos:
        raise UploadError(422, "UPLOAD_ARCHIVE_INVALID", "archive is empty")
    if len(infos) > settings.upload_max_files + 8:
        raise UploadError(413, "UPLOAD_LIMIT_EXCEEDED", "archive has too many entries")

    entries: list[tuple[zipfile.ZipInfo, PurePosixPath]] = []
    canonical_entries: dict[str, bool] = {}
    total_size = 0
    for info in infos:
        relative_path = PurePosixPath(
            _validate_relative_path(
                info.filename,
                allow_trailing_separator=info.is_dir(),
            )
        )
        canonical = _canonical_path(relative_path.as_posix())
        if canonical in canonical_entries:
            raise UploadError(400, "UPLOAD_PATH_UNSAFE", "archive has duplicate paths")
        canonical_entries[canonical] = info.is_dir()

        if info.flag_bits & 0x1:
            raise UploadError(
                422, "UPLOAD_ARCHIVE_INVALID", "encrypted ZIP is unsupported"
            )
        if info.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
            raise UploadError(
                415,
                "UPLOAD_ARCHIVE_INVALID",
                "archive compression method is unsupported",
            )
        _reject_special_zip_member(info)
        if info.is_dir():
            entries.append((info, relative_path))
            continue
        if info.file_size > settings.upload_max_file_bytes:
            raise UploadError(
                413, "UPLOAD_LIMIT_EXCEEDED", "archive member is too large"
            )
        total_size += info.file_size
        if total_size > settings.upload_max_total_bytes:
            raise UploadError(413, "UPLOAD_LIMIT_EXCEEDED", "archive expands too large")
        if info.file_size > 0:
            if info.compress_size <= 0:
                raise UploadError(
                    413, "UPLOAD_LIMIT_EXCEEDED", "archive ratio is unsafe"
                )
            ratio = info.file_size / info.compress_size
            if ratio > settings.upload_max_compression_ratio:
                raise UploadError(
                    413, "UPLOAD_LIMIT_EXCEEDED", "archive ratio is unsafe"
                )
        entries.append((info, relative_path))

    file_keys = {
        key for key, is_directory in canonical_entries.items() if not is_directory
    }
    for key in canonical_entries:
        parts = key.split("/")
        for index in range(1, len(parts)):
            if "/".join(parts[:index]) in file_keys:
                raise UploadError(
                    400,
                    "UPLOAD_PATH_UNSAFE",
                    "archive file and directory paths conflict",
                )
    return entries


def _reject_special_zip_member(info: zipfile.ZipInfo) -> None:
    mode = (info.external_attr >> 16) & 0xFFFF
    if info.create_system != 3 or mode == 0:
        return
    if stat.S_ISLNK(mode):
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "archive links are forbidden")
    if info.is_dir():
        if not stat.S_ISDIR(mode):
            raise UploadError(400, "UPLOAD_PATH_UNSAFE", "special archive member")
    elif not stat.S_ISREG(mode):
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "special archive member")


def _validate_relative_path(
    value: str,
    *,
    allow_nested: bool = True,
    allow_trailing_separator: bool = False,
) -> str:
    if not value or "\\" in value or "\x00" in value:
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "upload path is unsafe")
    if any(ord(character) < 32 for character in value):
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "upload path is unsafe")
    if allow_trailing_separator and value.endswith("/"):
        value = value[:-1]
    raw_parts = value.split("/")
    if any(part in {"", ".", ".."} for part in raw_parts):
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "upload path is unsafe")
    path = PurePosixPath(value)
    if path.is_absolute() or value.startswith("//") or ":" in value:
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "upload path is unsafe")
    if path == PurePosixPath(".") or ".." in path.parts or "." in path.parts:
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "upload path is unsafe")
    if not allow_nested and len(path.parts) != 1:
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "direct upload path is unsafe")
    if len(value) > 240:
        raise UploadError(400, "UPLOAD_PATH_UNSAFE", "upload path is too long")
    for component in path.parts:
        if (
            len(component) > 120
            or component != component.strip()
            or component.startswith(".")
            or component.endswith(".")
        ):
            raise UploadError(400, "UPLOAD_PATH_UNSAFE", "upload path is unsafe")
        stem = component.split(".", maxsplit=1)[0].upper()
        if stem in WINDOWS_RESERVED_NAMES:
            raise UploadError(400, "UPLOAD_PATH_UNSAFE", "upload path is unsafe")
    return path.as_posix()


def _canonical_path(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold()


def _parse_case_bytes(settings: ApiSettings, payload: bytes) -> Case:
    if len(payload) > settings.upload_max_case_json_bytes:
        raise UploadError(413, "UPLOAD_LIMIT_EXCEEDED", "case.json is too large")
    try:
        parsed = json.loads(payload.decode("utf-8"))
        return Case.model_validate(parsed)
    except (UnicodeDecodeError, json.JSONDecodeError, ValidationError) as exc:
        raise UploadError(422, "CASE_INVALID", "case.json is invalid") from exc


def _validate_case_payload(
    settings: ApiSettings,
    payload_root: Path,
    case: Case,
) -> list[ImageInspection]:
    expected_paths: set[str] = set()
    canonical_paths: set[str] = set()
    for case_image in case.post.images:
        safe_path = _validate_relative_path(case_image.path)
        if safe_path in {CASE_FILENAME, MANIFEST_FILENAME, CLAIM_FILENAME}:
            raise UploadError(422, "CASE_INVALID", "case image path is reserved")
        canonical = _canonical_path(safe_path)
        if canonical in canonical_paths:
            raise UploadError(422, "CASE_INVALID", "case image paths must be unique")
        canonical_paths.add(canonical)
        expected_paths.add(safe_path)

    actual_paths = {
        path.relative_to(payload_root).as_posix()
        for path in payload_root.rglob("*")
        if path.is_file()
    }
    if actual_paths != expected_paths | {CASE_FILENAME}:
        raise UploadError(
            422,
            "UPLOAD_FILE_SET_MISMATCH",
            "uploaded files do not exactly match case image paths",
        )
    expected_directories = {
        parent.as_posix()
        for relative_path in expected_paths
        for parent in PurePosixPath(relative_path).parents
        if parent != PurePosixPath(".")
    }
    actual_directories = {
        path.relative_to(payload_root).as_posix()
        for path in payload_root.rglob("*")
        if path.is_dir()
    }
    if actual_directories != expected_directories:
        raise UploadError(
            422,
            "UPLOAD_FILE_SET_MISMATCH",
            "archive contains unexpected directories",
        )

    images_by_path = {image.path: image for image in case.post.images}
    inspections: list[ImageInspection] = []
    for relative_path in sorted(expected_paths):
        destination = payload_root.joinpath(*PurePosixPath(relative_path).parts)
        if _is_reparse_point(destination):
            raise UploadError(
                400, "UPLOAD_PATH_UNSAFE", "uploaded image path is unsafe"
            )
        inspection = _inspect_image(settings, destination, relative_path)
        expected_hash = images_by_path[relative_path].sha256
        if inspection.sha256 != expected_hash:
            raise UploadError(
                422,
                "INPUT_HASH_MISMATCH",
                f"image hash does not match Case for {relative_path}",
            )
        inspections.append(inspection)
    return inspections


def _inspect_image(
    settings: ApiSettings,
    path: Path,
    relative_path: str,
) -> ImageInspection:
    payload = path.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(path) as image:
                image_format = image.format or ""
                width, height = image.size
                if width <= 0 or height <= 0:
                    raise UploadError(
                        422, "UPLOAD_IMAGE_INVALID", "image dimensions are invalid"
                    )
                if width * height > settings.upload_max_image_pixels:
                    raise UploadError(
                        413, "UPLOAD_LIMIT_EXCEEDED", "image has too many pixels"
                    )
                if getattr(image, "n_frames", 1) != 1:
                    raise UploadError(
                        415, "UPLOAD_IMAGE_INVALID", "animated images are unsupported"
                    )
                sensitive_tags = sorted(_collect_sensitive_exif_tags(image.getexif()))
                if sensitive_tags:
                    names = [ExifTags.TAGS.get(tag, str(tag)) for tag in sensitive_tags]
                    raise UploadError(
                        422,
                        "IMAGE_PRIVACY_METADATA_DETECTED",
                        "image contains sensitive EXIF metadata: " + ", ".join(names),
                    )
            with Image.open(path) as verification_image:
                verification_image.verify()
    except UploadError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        RuntimeError,
        SyntaxError,
        UnidentifiedImageError,
        ValueError,
    ) as exc:
        raise UploadError(
            422, "UPLOAD_IMAGE_INVALID", "image cannot be decoded"
        ) from exc

    allowed_extensions = ALLOWED_IMAGE_EXTENSIONS.get(image_format)
    if allowed_extensions is None:
        raise UploadError(415, "UPLOAD_IMAGE_INVALID", "image format is unsupported")
    if PurePosixPath(relative_path).suffix.lower() not in allowed_extensions:
        raise UploadError(
            415,
            "UPLOAD_TYPE_MISMATCH",
            "image extension does not match decoded format",
        )
    return ImageInspection(
        path=relative_path,
        sha256=digest,
        byte_size=len(payload),
        image_format=image_format,
        width=width,
        height=height,
    )


def _collect_sensitive_exif_tags(exif: Image.Exif) -> set[int]:
    sensitive_tags: set[int] = set()
    visited: set[int] = set()

    def visit_ifd(ifd: object) -> None:
        if isinstance(ifd, Mapping):
            tags = ifd.keys()
        else:
            raise UploadError(
                422,
                "IMAGE_PRIVACY_METADATA_DETECTED",
                "image contains an unreadable EXIF directory",
            )
        for raw_tag in tags:
            tag = int(raw_tag)
            if tag in SENSITIVE_EXIF_TAGS:
                sensitive_tags.add(tag)
            if tag not in {34665, 34853, 40965} or tag in visited:
                continue
            visited.add(tag)
            try:
                nested = exif.get_ifd(tag)
            except Exception as exc:
                raise UploadError(
                    422,
                    "IMAGE_PRIVACY_METADATA_DETECTED",
                    "image contains an unreadable EXIF directory",
                ) from exc
            visit_ifd(nested)

    visit_ifd(exif)
    return sensitive_tags


def _write_manifest(
    payload_root: Path,
    case: Case,
    mode: str,
    inspections: list[ImageInspection],
) -> None:
    _write_json(
        payload_root / MANIFEST_FILENAME,
        {
            "schema_version": "1.0",
            "case_id": case.case_id,
            "upload_mode": mode,
            "privacy_check": "passed",
            "images": [inspection.as_manifest_entry() for inspection in inspections],
        },
    )


def _claim_directory(claim_root: Path, case_id: str) -> Path:
    return claim_root / f"{case_id}.claim"


def _claim_marker_path(claim_path: Path, status_name: str, token: str) -> Path:
    if status_name not in CLAIM_STATUSES:
        raise ValueError("unsupported upload claim status")
    token_fingerprint = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return claim_path / f"{status_name}.{token_fingerprint}.json"


def _create_claim(
    claim_path: Path,
    case_id: str,
    token: str,
) -> None:
    try:
        claim_path.mkdir()
    except FileExistsError as exc:
        raise UploadError(
            409,
            "UPLOAD_PUBLICATION_IN_PROGRESS",
            f"another upload transaction is active for case {case_id}",
        ) from exc
    marker_path = _claim_marker_path(claim_path, CLAIM_STATUS_PUBLISHING, token)
    try:
        with marker_path.open("x", encoding="utf-8", newline="\n") as stream:
            serialized = _serialize_json(_claim_payload(case_id, token))
            stream.write(serialized)
    except OSError:
        try:
            claim_path.rmdir()
        except OSError:
            LOGGER.warning("incomplete upload claim directory remains: %s", claim_path)
        raise


def _claim_payload(case_id: str, token: str) -> dict[str, str]:
    return {
        "case_id": case_id,
        "transaction_token": token,
    }


def _transition_claim(
    claim_path: Path,
    case_id: str,
    token: str,
    current_status: str,
    next_status: str,
) -> bool:
    current_marker = _owned_claim_marker(
        claim_path,
        case_id,
        token,
        {current_status},
    )
    if current_marker is None:
        return False
    next_marker = _claim_marker_path(claim_path, next_status, token)
    if next_marker.exists():
        return False
    try:
        current_marker.rename(next_marker)
    except OSError:
        return False
    return _claim_marker_matches(next_marker, case_id, token)


def _write_json(path: Path, payload: object) -> None:
    path.write_text(_serialize_json(payload), encoding="utf-8", newline="\n")


def _serialize_json(payload: object) -> str:
    serialized = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True)
    return f"{serialized}\n"


def _read_claim_payload(marker_path: Path) -> dict[str, str] | None:
    try:
        payload = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    if not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in payload.items()
    ):
        return None
    return payload


def _claim_matches(
    claim_path: Path,
    case_id: str,
    token: str,
    statuses: set[str],
) -> bool:
    return _owned_claim_marker(claim_path, case_id, token, statuses) is not None


def _claim_marker_matches(
    marker_path: Path,
    case_id: str,
    token: str,
) -> bool:
    return _read_claim_payload(marker_path) == _claim_payload(case_id, token)


def _owned_claim_marker(
    claim_path: Path,
    case_id: str,
    token: str,
    statuses: set[str],
) -> Path | None:
    if not claim_path.is_dir() or _is_reparse_point(claim_path):
        return None
    matches = [
        marker_path
        for status_name in statuses
        if _claim_marker_matches(
            marker_path := _claim_marker_path(claim_path, status_name, token),
            case_id,
            token,
        )
    ]
    return matches[0] if len(matches) == 1 else None


def _read_claim_state(claim_path: Path, case_id: str) -> tuple[str, str] | None:
    if not claim_path.is_dir() or _is_reparse_point(claim_path):
        return None
    try:
        entries = list(claim_path.iterdir())
    except OSError:
        return None
    if len(entries) != 1 or not entries[0].is_file():
        return None
    marker_path = entries[0]
    payload = _read_claim_payload(marker_path)
    if payload is None or set(payload) != {"case_id", "transaction_token"}:
        return None
    if payload["case_id"] != case_id:
        return None
    token = payload["transaction_token"]
    for status_name in CLAIM_STATUSES:
        if marker_path == _claim_marker_path(claim_path, status_name, token):
            return status_name, token
    return None


def _remove_owned_claim(
    claim_path: Path,
    case_id: str,
    token: str,
    statuses: set[str],
) -> bool:
    marker_path = _owned_claim_marker(claim_path, case_id, token, statuses)
    if marker_path is None:
        return False
    try:
        marker_path.unlink()
    except FileNotFoundError:
        return False
    except OSError:
        LOGGER.warning("upload claim marker cleanup failed: %s", marker_path)
        return False
    try:
        claim_path.rmdir()
    except FileNotFoundError:
        return True
    except OSError:
        LOGGER.warning("upload claim directory cleanup failed: %s", claim_path)
        return False
    return True
