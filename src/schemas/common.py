"""TrustLens 数据合同共享类型与校验器。"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from enum import StrEnum
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import Annotated, TypeVar

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
)
from pydantic_core import PydanticCustomError


class StrictModel(BaseModel):
    """拒绝未知字段，并将合同对象保存为不可原地修改的快照。"""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )


class SchemaVersion(StrEnum):
    V1_0 = "1.0"


class ArtifactKind(StrEnum):
    MASK = "mask"
    HEATMAP = "heatmap"
    ALIGNMENT = "alignment"
    RAW_OUTPUT = "raw_output"
    VISUALIZATION = "visualization"


class Interpolation(StrEnum):
    NEAREST = "nearest"
    BILINEAR = "bilinear"
    BICUBIC = "bicubic"
    AREA = "area"
    LANCZOS = "lanczos"


class PaddingMode(StrEnum):
    CONSTANT = "constant"
    REFLECT = "reflect"
    REPLICATE = "replicate"


class AlignmentMethod(StrEnum):
    SIMILARITY = "similarity"
    AFFINE = "affine"
    PERSPECTIVE = "perspective"


class RunStatus(StrEnum):
    QUEUED = "queued"
    VALIDATING = "validating"
    PARSING = "parsing"
    ANALYZING = "analyzing"
    FUSING = "fusing"
    REPORTING = "reporting"
    COMPLETED = "completed"
    PARTIAL_FAILED = "partial_failed"
    FAILED = "failed"


class RuntimeProfile(StrEnum):
    LOCAL_FIXTURE = "local_fixture"
    LOCAL_FALLBACK = "local_fallback"
    SERVER_STANDARD = "server_standard"


class ModuleStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    TIMED_OUT = "timed_out"
    FAILED = "failed"
    FALLBACK_COMPLETED = "fallback_completed"


class RelationStatus(StrEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"
    INSUFFICIENT = "insufficient"


class RiskVerdict(StrEnum):
    LOW_RISK = "low_risk"
    MEDIUM_RISK = "medium_risk"
    HIGH_RISK = "high_risk"
    INSUFFICIENT = "insufficient"


class EvidenceStrength(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class InputQuality(StrEnum):
    ACCEPTABLE = "acceptable"
    DEGRADED = "degraded"
    UNUSABLE = "unusable"


class ReportDimension(StrEnum):
    CLAIM_VERIFICATION = "claim_verification"
    IMAGE_FORENSICS = "image_forensics"
    REVIEW_FORENSICS = "review_forensics"
    CROSS_MODAL = "cross_modal"


class DimensionStatus(StrEnum):
    COMPLETED = "completed"
    INSUFFICIENT = "insufficient"
    UNAVAILABLE = "unavailable"


class TargetType(StrEnum):
    IMAGE = "image"
    TEXT = "text"
    COMMENT = "comment"


class DatasetSplit(StrEnum):
    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"
    BLIND_TEST = "blind_test"


def _validate_safe_relative_path(value: str) -> str:
    normalized = value.replace("\\", "/")
    path = PurePosixPath(normalized)
    if (
        not normalized
        or normalized.startswith("//")
        or path.is_absolute()
        or path == PurePosixPath(".")
        or ".." in path.parts
        or ":" in normalized
    ):
        raise ValueError("unsafe relative path")
    return normalized


def _validate_timezone_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must include a timezone offset")
    return value


def _parse_contract_datetime(value: object) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("datetime must be an ISO 8601 string") from exc
    else:
        raise PydanticCustomError(
            "datetime_type",
            "datetime must be an ISO 8601 string or datetime",
        )
    return parsed


SAFE_IDENTIFIER_PATTERN = (
    r"^(?:[A-Za-z0-9]|[A-Za-z0-9][A-Za-z0-9_.-]{0,126}[A-Za-z0-9_-])$"
)


def is_safe_identifier(value: str) -> bool:
    return re.fullmatch(SAFE_IDENTIFIER_PATTERN, value) is not None


NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
SafeIdentifier = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=SAFE_IDENTIFIER_PATTERN),
]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
AccountSha256 = Annotated[
    str,
    StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$"),
]
SafeRelativePath = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
    AfterValidator(_validate_safe_relative_path),
]
TimezoneAwareDatetime = Annotated[
    datetime,
    BeforeValidator(_parse_contract_datetime),
    AfterValidator(_validate_timezone_aware),
]
UnitScore = Annotated[
    float,
    Field(strict=True, ge=0.0, le=1.0, allow_inf_nan=False),
]
FiniteFloat = Annotated[float, Field(strict=True, allow_inf_nan=False)]
NonNegativeInt = Annotated[int, Field(ge=0, strict=True)]
PositiveInt = Annotated[int, Field(gt=0, strict=True)]


def _freeze_string_mapping(value: dict[str, str]) -> Mapping[str, str]:
    return MappingProxyType(dict(value))


ReadOnlyStringMapping = Annotated[
    dict[NonEmptyStr, NonEmptyStr],
    AfterValidator(_freeze_string_mapping),
    PlainSerializer(lambda value: dict(value), return_type=dict[str, str]),
]

T = TypeVar("T")


def ensure_unique(values: Sequence[T], field_name: str) -> None:
    """在保持输入顺序的同时拒绝重复值。"""

    if len(values) != len(set(values)):
        raise ValueError(f"{field_name} must not contain duplicate values")
