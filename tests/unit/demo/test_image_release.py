from __future__ import annotations

import io

import pytest
from PIL import Image

from src.demo.image_release import ReleaseImageError, inspect_release_image


def _image_bytes(
    image_format: str = "JPEG", *, exif: Image.Exif | None = None
) -> bytes:
    output = io.BytesIO()
    save_options = {"exif": exif} if exif is not None else {}
    Image.new("RGB", (2, 2), color=(128, 64, 32)).save(
        output, format=image_format, **save_options
    )
    return output.getvalue()


def test_release_image_accepts_matching_static_image() -> None:
    inspection = inspect_release_image(_image_bytes(), ".jpg")

    assert inspection.image_format == "JPEG"
    assert (inspection.width, inspection.height) == (2, 2)


def test_release_image_rejects_format_extension_mismatch() -> None:
    with pytest.raises(ReleaseImageError, match="format_extension_mismatch"):
        inspect_release_image(_image_bytes("PNG"), ".jpg")


def test_release_image_rejects_sensitive_exif() -> None:
    exif = Image.Exif()
    exif[315] = "private author"

    with pytest.raises(ReleaseImageError, match="sensitive_exif"):
        inspect_release_image(_image_bytes(exif=exif), ".jpg")


def test_release_image_rejects_explicit_pixel_limit() -> None:
    with pytest.raises(ReleaseImageError, match="pixel_limit_exceeded"):
        inspect_release_image(_image_bytes(), ".jpg", max_pixels=3)
