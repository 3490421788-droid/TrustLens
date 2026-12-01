"""Shared image safety checks for competition release artifacts."""

from __future__ import annotations

import hashlib
import io
import warnings
from collections.abc import Mapping
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from src.source_quarantine import is_quarantined_image

MAX_RELEASE_IMAGE_PIXELS = 40_000_000
ALLOWED_FORMAT_SUFFIXES = {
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


class ReleaseImageError(ValueError):
    """An image cannot safely enter a competition release package."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class ReleaseImageInspection:
    image_format: str
    width: int
    height: int


def _has_sensitive_exif(exif: Image.Exif) -> bool:
    visited: set[int] = set()

    def visit(ifd: object) -> bool:
        if not isinstance(ifd, (Mapping, Image.Exif)):
            raise ReleaseImageError("unreadable_exif")
        for raw_tag in ifd:
            tag = int(raw_tag)
            if tag in SENSITIVE_EXIF_TAGS:
                return True
            if tag not in {34665, 34853, 40965} or tag in visited:
                continue
            visited.add(tag)
            try:
                nested_ifd = exif.get_ifd(tag)
            except Exception as exc:
                raise ReleaseImageError("unreadable_exif") from exc
            if visit(nested_ifd):
                return True
        return False

    return visit(exif)


def inspect_release_image(
    payload: bytes,
    expected_suffix: str,
    *,
    max_pixels: int = MAX_RELEASE_IMAGE_PIXELS,
) -> ReleaseImageInspection:
    """Decode and verify one image while enforcing release privacy and format rules."""

    if max_pixels <= 0:
        raise ValueError("max_pixels must be positive")
    if is_quarantined_image(hashlib.sha256(payload).hexdigest()):
        raise ReleaseImageError("source_quarantined")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(payload)) as image:
                image_format = (image.format or "").upper()
                width, height = image.size
                if width <= 0 or height <= 0:
                    raise ReleaseImageError("invalid_dimensions")
                if width * height > max_pixels:
                    raise ReleaseImageError("pixel_limit_exceeded")
                if getattr(image, "n_frames", 1) != 1:
                    raise ReleaseImageError("animated_image")
                allowed_suffixes = ALLOWED_FORMAT_SUFFIXES.get(image_format)
                if allowed_suffixes is None:
                    raise ReleaseImageError("unsupported_format")
                if expected_suffix.lower() not in allowed_suffixes:
                    raise ReleaseImageError("format_extension_mismatch")
                if _has_sensitive_exif(image.getexif()):
                    raise ReleaseImageError("sensitive_exif")
            with Image.open(io.BytesIO(payload)) as verification_image:
                verification_image.verify()
    except ReleaseImageError:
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
        raise ReleaseImageError("image_decode_failed") from exc
    return ReleaseImageInspection(
        image_format=image_format,
        width=width,
        height=height,
    )
