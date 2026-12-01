"""Conservative input-quality flags backed by local robustness diagnostics."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ForensicInputQuality:
    evidence_strength: str
    input_quality: str
    limitations: tuple[str, ...]


def _is_lossy_webp(image_bytes: bytes) -> bool:
    if (
        len(image_bytes) < 20
        or not image_bytes.startswith(b"RIFF")
        or image_bytes[8:12] != b"WEBP"
    ):
        return False
    declared_end = int.from_bytes(image_bytes[4:8], "little") + 8
    if declared_end > len(image_bytes) or declared_end < 20:
        return False
    offset = 12
    while offset + 8 <= declared_end:
        fourcc = image_bytes[offset : offset + 4]
        chunk_size = int.from_bytes(image_bytes[offset + 4 : offset + 8], "little")
        chunk_end = offset + 8 + chunk_size
        if chunk_end > declared_end:
            return False
        if fourcc == b"VP8 ":
            return True
        if fourcc == b"VP8L":
            return False
        offset = chunk_end + (chunk_size % 2)
    return False


def assess_aigc_input_quality(image_bytes: bytes) -> ForensicInputQuality:
    """Downgrade known lossy containers without changing the raw ranking score."""
    lossy_container: str | None = None
    if image_bytes.startswith(b"\xff\xd8\xff"):
        lossy_container = "JPEG"
    elif _is_lossy_webp(image_bytes):
        lossy_container = "有损 WebP"
    if lossy_container is not None:
        return ForensicInputQuality(
            evidence_strength="low",
            input_quality="degraded",
            limitations=(
                f"输入为{lossy_container}；本机合成预览矩阵显示重新编码会使 AIDE 与 CO-SPY 原生分数显著漂移，当前证据强度已降级。",
                f"{lossy_container}降级是输入质量保护，不代表图片真实或伪造。",
            ),
        )
    return ForensicInputQuality(
        evidence_strength="medium",
        input_quality="acceptable",
        limitations=(),
    )
