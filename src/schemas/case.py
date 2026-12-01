"""标准化核验输入 Case。"""

from __future__ import annotations

from typing import Annotated, Self

from pydantic import Field, model_validator

from src.source_quarantine import is_quarantined_image

from .common import (
    AccountSha256,
    NonEmptyStr,
    SafeIdentifier,
    SafeRelativePath,
    SchemaVersion,
    Sha256,
    StrictModel,
    TimezoneAwareDatetime,
    ensure_unique,
)


class CaseImage(StrictModel):
    image_id: NonEmptyStr
    path: SafeRelativePath
    role: NonEmptyStr
    sha256: Sha256


class Post(StrictModel):
    content: NonEmptyStr
    images: Annotated[tuple[CaseImage, ...], Field(min_length=1, max_length=6)]


class Comment(StrictModel):
    comment_id: NonEmptyStr
    text: NonEmptyStr
    timestamp: TimezoneAwareDatetime | None
    rating: (
        Annotated[
            float,
            Field(strict=True, ge=0.0, le=5.0, allow_inf_nan=False),
        ]
        | None
    )
    account_id_hash: AccountSha256 | None


class CaseMetadata(StrictModel):
    platform: NonEmptyStr
    product_name: NonEmptyStr | None
    ingested_at: TimezoneAwareDatetime


class Case(StrictModel):
    schema_version: SchemaVersion
    case_id: SafeIdentifier
    source_type: NonEmptyStr
    post: Post
    comments: tuple[Comment, ...]
    metadata: CaseMetadata

    @model_validator(mode="after")
    def validate_unique_child_ids(self) -> Self:
        if any(is_quarantined_image(image.sha256) for image in self.post.images):
            raise ValueError(
                "SOURCE_QUARANTINED: image provenance and permission unresolved"
            )
        ensure_unique(
            [image.image_id for image in self.post.images],
            "image_id",
        )
        ensure_unique(
            [comment.comment_id for comment in self.comments],
            "comment_id",
        )
        return self
