"""Stage-R claim60 data-only contracts; no production materialization authority."""

from __future__ import annotations

import ctypes
import hashlib
import json
import math
import ntpath
import os
import re
import stat
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any

__all__ = [
    "Claim60Error",
    "canonical",
    "derive_frozen_mapping",
    "validate_record_bytes",
]
LABELS = ("efficacy", "absolute", "time_bound", "medical", "endorsement")
DATA_SHA = "3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140"
DATA_SIZE = 94573
DATA_COUNT = 60
SCHEMA_SHA = "115aeb4647799ae39783a312e876913707e053e3c852ce2a080f3dc6e968346c"
CONTENT_REVIEW = (
    "4017c3ce34bdc0f65e45f1b856fa97b3b34796b5",
    "docs/reviews/a-claim-type-development-v3-2026-09-15/README.md",
    5403,
    "40958cc7cf607926ed279e93c4367d6573f2aabf197eccb5e30895ef2cf8e989",
)
USE_REVIEW = (
    "273a64979c29aa0a9f456409fd3e006469f8a74a",
    "docs/reviews/a-claim-type-60-label-use-decision-2026-10-01.md",
    8559,
    "3690839348592f0a2f24b1024f9db50321a4a0b1180e12c0b36945008e13962b",
)
SCOPE_REVIEW = (
    "2d26f5f85dac0dcc4908e15fd407795360f6b28c",
    "docs/reviews/a-claim-type-60-external-record-scope-review-2026-10-01.md",
    12654,
    "669f57aae19839cdc1ada8c38066f48160bb87a3b8eca805792bcfdcdb2c74f0",
)
ROW_FIELDS = frozenset(
    {
        "sample_id",
        "group_id",
        "text",
        "text_sha256",
        "target",
        "proposed_labels",
        "approved_labels",
        "review_status",
        "created_by_role",
        "reviewed_by_role",
        "approved_at",
        "dataset_version",
        "dataset_role",
        "development_partition",
        "split_proposal",
        "split_frozen",
        "template_family_id",
        "source",
        "license_or_permission",
        "training_authorized",
        "factual_truth_label",
    }
)
SOURCE_FIELDS = frozenset(
    {
        "source_type",
        "generation_tool",
        "exact_model_id",
        "exact_model_id_status",
        "recipe_version",
        "external_text_copied",
        "human_responsibility",
    }
)
PERMISSION_FIELDS = frozenset(
    {
        "status",
        "basis",
        "allowed_uses",
        "public_redistribution",
        "synthetic_disclosure_required",
    }
)
ROW_DOMAIN = b"trustlens.claim60.row.v1\x00"
MAP_DOMAIN = b"trustlens.claim60.mapping.v1\x00"
RECORD_LIMIT = 131072
KNOWN_ATTRIBUTES = 0x0002EFB7
_SHA = re.compile(r"[0-9a-f]{64}\Z")


class Claim60Error(ValueError):
    """Bounded codes only; never include private text or machine paths."""


def fail(code: str, path: str = "$") -> None:
    raise Claim60Error(f"{code}:{path}")


def sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _finite_unicode(value: Any, path: str = "$") -> None:
    if type(value) is float and not math.isfinite(value):
        fail("NONFINITE", path)
    if type(value) is str:
        try:
            value.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            fail("UNICODE_INVALID", path)
    elif type(value) is dict:
        for k, v in value.items():
            _finite_unicode(k, path + ".<key>")
            _finite_unicode(v, path + "." + k if len(k) <= 64 else path + ".<long-key>")
    elif type(value) is list:
        for i, v in enumerate(value):
            _finite_unicode(v, f"{path}[{i}]")


def canonical(value: Any) -> bytes:
    _finite_unicode(value)
    try:
        return (
            json.dumps(
                value,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            + "\n"
        ).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        fail("CANONICAL_INVALID")


def strict_json(payload: bytes, *, limit: int = RECORD_LIMIT) -> Any:
    if type(payload) is not bytes:
        fail("BYTES_REQUIRED")
    if len(payload) > limit:
        fail("SIZE_LIMIT")
    if (
        payload.startswith(b"\xef\xbb\xbf")
        or b"\r" in payload
        or not payload.endswith(b"\n")
    ):
        fail("UTF8_LF_REQUIRED")

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                fail("DUPLICATE_KEY")
            result[key] = value
        return result

    def constant(_):
        fail("NONFINITE")

    try:
        value = json.loads(
            payload.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant
        )
        _finite_unicode(value)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        fail("JSON_INVALID")
    return value


def exact(actual: Any, expected: Any, path: str = "$") -> None:
    if type(actual) is not type(expected):
        fail("TYPE", path)
    if type(expected) is dict:
        if set(actual) != set(expected):
            fail("FIELDS", path)
        for key in expected:
            exact(actual[key], expected[key], path + "." + key)
    elif type(expected) is list:
        if len(actual) != len(expected):
            fail("LENGTH", path)
        for i, (a, e) in enumerate(zip(actual, expected, strict=True)):
            exact(a, e, f"{path}[{i}]")
    elif actual != expected:
        fail("VALUE", path)


def _fields(value, keys, path):
    if type(value) is not dict or set(value) != set(keys):
        fail("FIELDS", path)


def _string(value, path, *, nullable=False):
    if nullable and value is None:
        return
    if type(value) is not str or not value or len(value) > 4096:
        fail("STRING", path)


def _derive_mapping(payload: bytes, *, size: int, digest: str) -> dict[str, Any]:
    """Pure helper; rebound expectations in tests are synthetic, not authority."""
    if type(size) is not int or type(digest) is not str or not _SHA.fullmatch(digest):
        fail("IDENTITY_TYPE")
    if type(payload) is not bytes or len(payload) != size or sha(payload) != digest:
        fail("DATA_RAW_IDENTITY")
    if (
        size > RECORD_LIMIT
        or payload.startswith(b"\xef\xbb\xbf")
        or b"\r" in payload
        or not payload.endswith(b"\n")
    ):
        fail("UTF8_LF_REQUIRED")
    # Split only LF; Unicode separator characters within text aren't row breaks.
    lines = [line + b"\n" for line in payload[:-1].split(b"\n")]
    if len(lines) != DATA_COUNT:
        fail("ROW_COUNT")
    mapping, ids, hashes = [], set(), set()
    for index, raw in enumerate(lines, 1):
        row = strict_json(raw)
        path = f"$[{index}]"
        _fields(row, ROW_FIELDS, path)
        for field in (
            "sample_id",
            "group_id",
            "text",
            "text_sha256",
            "created_by_role",
            "template_family_id",
        ):
            _string(row[field], path + "." + field)
        for field in ("reviewed_by_role", "approved_at"):
            _string(row[field], path + "." + field, nullable=True)
        if len(row["sample_id"]) > 128 or row["sample_id"] in ids:
            fail("ROW_ID", path)
        if (
            not _SHA.fullmatch(row["text_sha256"])
            or sha(row["text"].encode("utf-8")) != row["text_sha256"]
        ):
            fail("TEXT_SHA", path)
        if row["text_sha256"] in hashes:
            fail("DUPLICATE_TEXT_SHA", path)
        ids.add(row["sample_id"])
        hashes.add(row["text_sha256"])
        fixed = {
            "approved_labels": None,
            "reviewed_by_role": None,
            "approved_at": None,
            "review_status": "draft",
            "training_authorized": False,
            "factual_truth_label": None,
            "dataset_version": "claim_type_development_pipeline_smoke_2026-09-15_v3",
            "dataset_role": "development_pipeline_smoke",
            "development_partition": "development",
            "split_proposal": None,
            "split_frozen": False,
        }
        for key, expected in fixed.items():
            exact(row[key], expected, path + "." + key)
        target = row["target"]
        exact(target, {"start": 0, "end": len(row["text"])}, path + ".target")
        source = row["source"]
        _fields(source, SOURCE_FIELDS, path + ".source")
        for key in SOURCE_FIELDS - {"external_text_copied", "exact_model_id"}:
            _string(source[key], path + ".source." + key)
        _string(
            source["exact_model_id"], path + ".source.exact_model_id", nullable=True
        )
        exact(
            source["source_type"],
            "team_created_ai_assisted_synthetic_text",
            path + ".source.source_type",
        )
        exact(
            source["external_text_copied"], False, path + ".source.external_text_copied"
        )
        permission = row["license_or_permission"]
        _fields(permission, PERMISSION_FIELDS, path + ".license_or_permission")
        for key in ("status", "basis"):
            _string(permission[key], path + ".license_or_permission." + key)
        for key, expected in (
            ("public_redistribution", False),
            ("synthetic_disclosure_required", True),
        ):
            exact(permission[key], expected, path + ".license_or_permission." + key)
        uses = permission["allowed_uses"]
        if (
            type(uses) is not list
            or any(type(x) is not str or not x for x in uses)
            or len(set(uses)) != len(uses)
            or "internal_supervised_training_pipeline_smoke_after_independent_approval"
            not in uses
        ):
            fail("PERMISSION_USES", path)
        labels = row["proposed_labels"]
        if (
            type(labels) is not list
            or any(type(x) is not str or x not in LABELS for x in labels)
            or len(set(labels)) != len(labels)
        ):
            fail("LABELS", path)
        entry = {
            "ordinal": index,
            "sample_id": row["sample_id"],
            "text_sha256": row["text_sha256"],
            "source_row_raw_sha256": sha(raw),
            "target": dict(target),
            "proposed_labels": list(labels),
            "label_vector": [int(x in labels) for x in LABELS],
        }
        entry["row_identity_sha256"] = sha(ROW_DOMAIN + canonical(entry))
        mapping.append(entry)
    return {"mapping": mapping, "mapping_sha256": sha(MAP_DOMAIN + canonical(mapping))}


def derive_frozen_mapping(payload: bytes) -> dict[str, Any]:
    return _derive_mapping(payload, size=DATA_SIZE, digest=DATA_SHA)


def _schema_validate(value, schema, path="$"):
    types = {
        "object": dict,
        "array": list,
        "string": str,
        "integer": int,
        "boolean": bool,
        "null": type(None),
    }
    if "type" in schema and type(value) is not types[schema["type"]]:
        fail("TYPE", path)
    if "const" in schema:
        exact(value, schema["const"], path)
    if "enum" in schema and not any(
        type(value) is type(x) and value == x for x in schema["enum"]
    ):
        fail("ENUM", path)
    if type(value) is dict:
        _fields(value, schema["required"], path)
        for key in schema["properties"]:
            _schema_validate(value[key], schema["properties"][key], path + "." + key)
    if type(value) is list:
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get(
            "maxItems", RECORD_LIMIT
        ):
            fail("LENGTH", path)
        if schema.get("uniqueItems") and len({canonical(x) for x in value}) != len(
            value
        ):
            fail("UNIQUE", path)
        for i, item in enumerate(value):
            _schema_validate(item, schema["items"], f"{path}[{i}]")
    if type(value) is str:
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get(
            "maxLength", RECORD_LIMIT
        ):
            fail("STRING_LENGTH", path)
        if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
            fail("PATTERN", path)
    if type(value) is int and (
        value < schema.get("minimum", -RECORD_LIMIT)
        or value > schema.get("maximum", RECORD_LIMIT)
    ):
        fail("RANGE", path)


def validate_record_shape(payload: bytes, schema_bytes: bytes) -> dict:
    if type(schema_bytes) is not bytes or sha(schema_bytes) != SCHEMA_SHA:
        fail("SCHEMA_RAW_IDENTITY")
    schema = strict_json(schema_bytes)
    value = strict_json(payload)
    _schema_validate(value, schema)
    if canonical(value) != payload:
        fail("RECORD_NONCANONICAL")
    return value


def _verify_mapping_record(value, derived):
    exact(value["mapping"], derived["mapping"], "$.mapping")
    exact(value["mapping_sha256"], derived["mapping_sha256"], "$.mapping_sha256")


def validate_record_bytes(
    payload: bytes, data_bytes: bytes, schema_bytes: bytes, *, record_sha256: str
) -> dict:
    """Pure consistency check. This returns data, never execution authority."""
    if (
        type(record_sha256) is not str
        or not _SHA.fullmatch(record_sha256)
        or sha(payload) != record_sha256
    ):
        fail("RECORD_RAW_IDENTITY")
    value = validate_record_shape(payload, schema_bytes)
    _verify_mapping_record(value, derive_frozen_mapping(data_bytes))
    return value


def _lexical_path(root: Path, relative: str) -> Path:
    if os.name != "nt":
        fail("WINDOWS_REQUIRED")
    root_s = str(root)
    drive, rest = ntpath.splitdrive(root_s)
    if (
        not re.fullmatch(r"[A-Z]:", drive)
        or not rest.startswith("\\")
        or root_s.startswith("\\")
        or root_s != ntpath.normpath(root_s)
    ):
        fail("ROOT_LEXICAL")
    if (
        type(relative) is not str
        or not relative
        or "\\" in relative
        or relative.startswith("/")
    ):
        fail("PATH_LEXICAL")
    reserved = re.compile(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?\Z")
    components = relative.split("/")
    for part in components + list(Path(rest).parts)[1:]:
        if (
            part in ("", ".", "..")
            or part[-1:] in (" ", ".")
            or any(x in part for x in ':<>"|?*')
            or any(ord(x) < 32 for x in part)
            or reserved.fullmatch(part)
        ):
            fail("PATH_LEXICAL")
    return root.joinpath(*components)


def _metadata(path: Path, directory: bool):
    try:
        meta = path.lstat()
    except OSError:
        fail("METADATA_UNKNOWN")
    _check_meta(meta, directory)
    return meta


def _check_meta(meta, directory: bool):
    keys = (
        "st_dev",
        "st_ino",
        "st_mode",
        "st_size",
        "st_mtime_ns",
        "st_ctime_ns",
        "st_file_attributes",
    )
    if any(
        type(getattr(meta, k, None)) is not int or getattr(meta, k) < 0 for k in keys
    ):
        fail("METADATA_UNKNOWN")
    attrs = meta.st_file_attributes
    if attrs & ~KNOWN_ATTRIBUTES or attrs & 0x400 or (attrs & 0x80 and attrs != 0x80):
        fail("METADATA_UNSAFE")
    if directory != stat.S_ISDIR(meta.st_mode) or (
        not directory and not stat.S_ISREG(meta.st_mode)
    ):
        fail("METADATA_TYPE")


def _identity(meta):
    return (
        meta.st_dev,
        meta.st_ino,
        meta.st_mode,
        meta.st_size,
        meta.st_mtime_ns,
        meta.st_ctime_ns,
        meta.st_file_attributes,
    )


class _Win32:
    """Deferred standard-library Win32 handles; imports have no file effects."""

    def __init__(self):
        if os.name != "nt":
            fail("WINDOWS_REQUIRED")
        from ctypes import wintypes

        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.create = self.k.CreateFileW
        self.create.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        self.create.restype = wintypes.HANDLE
        self.close = self.k.CloseHandle
        self.close.argtypes = [wintypes.HANDLE]
        self.close.restype = wintypes.BOOL

        class FileInfo(ctypes.Structure):
            _fields_ = [
                ("attributes", wintypes.DWORD),
                ("created", wintypes.FILETIME),
                ("accessed", wintypes.FILETIME),
                ("written", wintypes.FILETIME),
                ("volume", wintypes.DWORD),
                ("size_high", wintypes.DWORD),
                ("size_low", wintypes.DWORD),
                ("links", wintypes.DWORD),
                ("index_high", wintypes.DWORD),
                ("index_low", wintypes.DWORD),
            ]

        self.info_type = FileInfo
        self.info = self.k.GetFileInformationByHandle
        self.info.argtypes = [wintypes.HANDLE, ctypes.POINTER(FileInfo)]
        self.info.restype = wintypes.BOOL
        self.flush_api = self.k.FlushFileBuffers
        self.flush_api.argtypes = [wintypes.HANDLE]
        self.flush_api.restype = wintypes.BOOL

    def verify(self, handle, meta):
        info = self.info_type()
        if not self.info(handle, ctypes.byref(info)):
            fail("HANDLE_METADATA_UNKNOWN")
        if (info.index_high << 32 | info.index_low, info.attributes) != (
            meta.st_ino,
            meta.st_file_attributes,
        ):
            fail("HANDLE_IDENTITY_RACE")

    def flush(self, handle):
        if not self.flush_api(handle):
            fail("FLUSH_FAILED")

    def open(self, path, *, directory=False, create=False):
        access = (
            0x80
            if directory
            else (0x40000000 | 0x80000000 | 0x80 if create else 0x80000000 | 0x80)
        )
        handle = self.create(
            str(path),
            access,
            1 if not create else 0,
            None,
            1 if create else 3,
            0x00200000 | (0x02000000 if directory else 0),
            None,
        )
        if handle == ctypes.c_void_p(-1).value:
            fail("EXCLUSIVE_CREATE_FAILED" if create else "HANDLE_OPEN_FAILED")
        return handle

    def release(self, handle):
        if not self.close(handle):
            fail("HANDLE_CLOSE_FAILED")

    def descriptor(self, handle, *, writable=False):
        import msvcrt

        try:
            return msvcrt.open_osfhandle(
                handle, (os.O_RDWR if writable else os.O_RDONLY) | os.O_BINARY
            )
        except OSError:
            try:
                self.release(handle)
            except Claim60Error:
                pass
            fail("DESCRIPTOR_FAILED")


@contextmanager
def _held_parents(path: Path):
    api = _Win32()
    holders = []
    primary = None
    try:
        for parent in reversed(path.parents):
            before = _metadata(parent, True)
            handle = api.open(parent, directory=True)
            holders.append((parent, handle, before))
            api.verify(handle, before)
            if _identity(_metadata(parent, True)) != _identity(before):
                fail("ANCESTOR_RACE")
        yield api, holders
        _parents_unchanged(holders)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        release_error = None
        for _, handle, _ in reversed(holders):
            try:
                api.release(handle)
            except Claim60Error as exc:
                release_error = release_error or exc
        if primary is None and release_error is not None:
            raise release_error


def _parents_unchanged(holders):
    for parent, _, before in holders:
        # Directory size/mtime can legitimately change when a child is created;
        # stable directory identity/attributes are still required.
        after = _metadata(parent, True)
        if (after.st_dev, after.st_ino, after.st_mode, after.st_file_attributes) != (
            before.st_dev,
            before.st_ino,
            before.st_mode,
            before.st_file_attributes,
        ):
            fail("ANCESTOR_RACE")


def _read_public_owned(root: Path, relative: str, *, size: int, digest: str) -> bytes:
    path = _lexical_path(root, relative)
    if (
        type(size) is not int
        or size < 0
        or size > RECORD_LIMIT
        or type(digest) is not str
        or not _SHA.fullmatch(digest)
    ):
        fail("PUBLIC_IDENTITY_INVALID")
    with _held_parents(path) as (api, holders):
        before = _metadata(path, False)
        if before.st_size != size:
            fail("PUBLIC_SIZE")
        handle = api.open(path)
        try:
            api.verify(handle, before)
        except BaseException:
            try:
                api.release(handle)
            except Claim60Error:
                pass
            raise
        fd = api.descriptor(handle)
        try:
            opened = os.fstat(fd)
            # Handle and descriptor identities must match the checked path.
            if (opened.st_dev, opened.st_ino, opened.st_mode, opened.st_size) != (
                before.st_dev,
                before.st_ino,
                before.st_mode,
                before.st_size,
            ):
                fail("FILE_RACE")
            data = bytearray()
            while len(data) <= size:
                chunk = os.read(fd, min(8192, size + 1 - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
            if _identity(_metadata(path, False)) != _identity(before):
                fail("FILE_RACE")
            _parents_unchanged(holders)
        except OSError:
            fail("FILE_IO_FAILED")
        finally:
            active_error = sys.exc_info()[0] is not None
            try:
                os.close(fd)
            except OSError:
                if not active_error:
                    fail("DESCRIPTOR_CLOSE_FAILED")
    payload = bytes(data)
    if len(payload) != size or sha(payload) != digest:
        fail("PUBLIC_RAW_IDENTITY")
    return payload


def _check_absent(root: Path, relative: str):
    path = _lexical_path(root, relative)
    with _held_parents(path) as (_, holders):
        try:
            path.lstat()
        except FileNotFoundError:
            _parents_unchanged(holders)
            return
        except OSError:
            fail("RECORD_STATE_UNKNOWN")
        fail("RECORD_ALREADY_EXISTS")


def _write_synthetic_fixture(root: Path, payload: bytes) -> None:
    """Private test helper; cannot emit a schema-valid production record."""
    value = strict_json(payload)
    _fields(value, {"schema_version", "fixture"}, "$")
    exact(
        value["schema_version"],
        "claim60_synthetic_filesystem_fixture_v1",
        "$.schema_version",
    )
    if canonical(value) != payload:
        fail("FIXTURE_NONCANONICAL")
    path = _lexical_path(root, "claim60.synthetic-fixture.json")
    with _held_parents(path) as (api, holders):
        try:
            path.lstat()
        except FileNotFoundError:
            pass
        except OSError:
            fail("OUTPUT_STATE_UNKNOWN")
        else:
            fail("OUTPUT_EXISTS")
        handle = api.open(path, create=True)
        fd = api.descriptor(handle, writable=True)
        # Any failure after CREATE_NEW preserves the file; no cleanup/retry.
        try:
            initial = os.fstat(fd)
            created = _metadata(path, False)
            api.verify(handle, created)
            if (initial.st_dev, initial.st_ino, initial.st_mode, initial.st_size) != (
                created.st_dev,
                created.st_ino,
                created.st_mode,
                created.st_size,
            ) or initial.st_size != 0:
                fail("OUTPUT_RACE")
            view = memoryview(payload)
            while view:
                count = os.write(fd, view)
                if count <= 0:
                    fail("WRITE_FAILED")
                view = view[count:]
            api.flush(handle)
            os.fsync(fd)
            os.lseek(fd, 0, os.SEEK_SET)
            readback = os.read(fd, len(payload) + 1)
            final = _metadata(path, False)
            api.verify(handle, final)
            if (initial.st_dev, initial.st_ino, initial.st_mode) != (
                final.st_dev,
                final.st_ino,
                final.st_mode,
            ) or final.st_size != len(payload):
                fail("OUTPUT_RACE")
            _parents_unchanged(holders)
            if readback != payload:
                fail("READBACK_FAILED")
        except OSError:
            fail("FILE_IO_FAILED")
        finally:
            active_error = sys.exc_info()[0] is not None
            try:
                os.close(fd)
            except OSError:
                if not active_error:
                    fail("DESCRIPTOR_CLOSE_FAILED")


def _report_blob(root: Path, review: tuple) -> bytes:
    commit, relative, size, digest = review
    # Force local-only reads even if the caller explicitly enables lazy fetch.
    child_env = dict(os.environ)
    child_env["GIT_NO_LAZY_FETCH"] = "1"
    try:
        result = subprocess.run(
            ["git", "show", f"{commit}:{relative}"],
            cwd=root,
            capture_output=True,
            check=False,
            env=child_env,
            timeout=10,
        )
    except subprocess.TimeoutExpired:
        fail("REPORT_GIT_TIMEOUT")
    except OSError:
        fail("REPORT_GIT_FAILED")
    if result.returncode or len(result.stdout) != size or sha(result.stdout) != digest:
        fail("REPORT_RAW_IDENTITY")
    return result.stdout
