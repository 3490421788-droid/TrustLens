"""Pydantic contracts for the frozen, offline knowledge-base snapshot."""

from datetime import date
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SHA256_RE = r"^[0-9a-f]{64}$"


class KBSource(BaseModel):
    """One immutable source document and its provenance."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{2,63}$")
    title: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    publisher: str = Field(min_length=1)
    published_at: date | None = None
    retrieved_at: date
    scope: str = Field(min_length=1)
    source_type: Literal["official_primary", "official_mirror", "brand_first_party"]
    evidence_tier: Literal["T1", "T2", "T3"]
    original_issuer: str = Field(min_length=1)
    source_page_path: str | None = None
    source_page_sha256: str | None = Field(default=None, pattern=SHA256_RE)
    source_page_size_bytes: int | None = Field(default=None, gt=0)
    raw_path: str = Field(min_length=1)
    raw_sha256: str = Field(pattern=SHA256_RE)
    raw_size_bytes: int = Field(gt=0)
    source_sha256: str = Field(pattern=SHA256_RE)
    document_format: Literal["markdown", "text", "html"]
    local_path: str = Field(min_length=1)
    license_note: str = Field(min_length=1)
    validity_note: str = Field(min_length=1)

    @field_validator("local_path", "raw_path", "source_page_path")
    @classmethod
    def relative_local_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        path = Path(value)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("local_path must be a safe relative path")
        return value.replace("\\", "/")

    @model_validator(mode="after")
    def source_page_fields_move_together(self) -> Self:
        page_fields = (
            self.source_page_path,
            self.source_page_sha256,
            self.source_page_size_bytes,
        )
        if any(value is not None for value in page_fields) and not all(
            value is not None for value in page_fields
        ):
            raise ValueError("source page path, hash and size must move together")
        return self


class KBChunk(BaseModel):
    """A deterministic text span that can be cited by a later Claim."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: str
    chunk_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{2,127}$")
    text: str = Field(min_length=1)
    section: str = Field(min_length=1)
    page: int | None = Field(default=None, ge=1)
    char_start: int = Field(ge=0)
    char_end: int = Field(gt=0)
    source_sha256: str = Field(pattern=SHA256_RE)

    @field_validator("char_end")
    @classmethod
    def end_after_start(cls, value: int, info):
        start = info.data.get("char_start")
        if start is not None and value <= start:
            raise ValueError("char_end must be greater than char_start")
        return value
