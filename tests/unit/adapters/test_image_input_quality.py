from __future__ import annotations

from src.adapters.image_input_quality import assess_aigc_input_quality


def _webp(*chunks: tuple[bytes, bytes]) -> bytes:
    body = b"WEBP"
    for fourcc, payload in chunks:
        body += fourcc + len(payload).to_bytes(4, "little") + payload
        if len(payload) % 2:
            body += b"\x00"
    return b"RIFF" + len(body).to_bytes(4, "little") + body


def test_jpeg_bytes_downgrade_aigc_evidence_without_a_verdict() -> None:
    quality = assess_aigc_input_quality(b"\xff\xd8\xff\xe0jpeg payload")

    assert quality.input_quality == "degraded"
    assert quality.evidence_strength == "low"
    assert len(quality.limitations) == 2
    assert all("真实" in text or "JPEG" in text for text in quality.limitations)


def test_non_jpeg_bytes_keep_existing_quality() -> None:
    quality = assess_aigc_input_quality(b"\x89PNG\r\n\x1a\n")

    assert quality.input_quality == "acceptable"
    assert quality.evidence_strength == "medium"
    assert quality.limitations == ()


def test_lossy_webp_magic_downgrades_aigc_evidence() -> None:
    quality = assess_aigc_input_quality(_webp((b"VP8 ", b"lossy payload")))

    assert quality.input_quality == "degraded"
    assert quality.evidence_strength == "low"
    assert all("WebP" in text for text in quality.limitations)


def test_lossless_webp_magic_is_not_downgraded_without_evidence() -> None:
    quality = assess_aigc_input_quality(_webp((b"VP8L", b"lossless payload")))

    assert quality.input_quality == "acceptable"
    assert quality.evidence_strength == "medium"
    assert quality.limitations == ()


def test_extended_webp_with_lossy_payload_is_downgraded() -> None:
    quality = assess_aigc_input_quality(
        _webp((b"VP8X", b"\x00" * 10), (b"ALPH", b"alpha"), (b"VP8 ", b"lossy"))
    )

    assert quality.input_quality == "degraded"
    assert all("WebP" in text for text in quality.limitations)


def test_truncated_webp_chunk_is_not_treated_as_lossy() -> None:
    malformed = b"RIFF\x20\x00\x00\x00WEBPVP8 \xff\xff\xff\x7fshort"

    quality = assess_aigc_input_quality(malformed)

    assert quality.input_quality == "acceptable"
