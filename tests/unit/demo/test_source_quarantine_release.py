import hashlib

import pytest

from src import source_quarantine
from src.demo.image_release import ReleaseImageError, inspect_release_image


def test_release_checks_actual_payload_not_filename(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = b"known quarantined bytes"
    monkeypatch.setattr(
        source_quarantine,
        "QUARANTINED_IMAGE_SHA256",
        frozenset({hashlib.sha256(payload).hexdigest()}),
    )
    with pytest.raises(ReleaseImageError, match="source_quarantined"):
        inspect_release_image(payload, ".png")


def test_hash_list_complete_and_normalized() -> None:
    hashes = source_quarantine.QUARANTINED_IMAGE_SHA256
    assert len(hashes) == 43
    assert all(
        len(value) == 64 and set(value) <= set("0123456789abcdef") for value in hashes
    )
    assert not source_quarantine.is_quarantined_image("a" * 64)
