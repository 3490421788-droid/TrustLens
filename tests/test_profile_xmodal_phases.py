from dataclasses import dataclass
from io import BytesIO

from PIL import Image

from scripts.profile_xmodal_phases import _resize_for_qwen, _review_fingerprint


@dataclass(frozen=True)
class _Decision:
    payload: dict[str, object]

    def model_dump(self, *, mode: str) -> dict[str, object]:
        assert mode == "json"
        return self.payload


@dataclass(frozen=True)
class _Review:
    decision: _Decision
    attempts: int
    fallback_used: bool


def test_review_fingerprint_is_stable_for_key_order() -> None:
    first = _Review(_Decision({"status": "unknown", "summary": "x"}), 1, False)
    second = _Review(_Decision({"summary": "x", "status": "unknown"}), 1, False)

    assert _review_fingerprint(first) == _review_fingerprint(second)


def test_resize_for_qwen_preserves_identity_and_bounds_image() -> None:
    buffer = BytesIO()
    Image.new("RGB", (120, 80), (10, 20, 30)).save(buffer, format="PNG")
    marker = object()

    resized = _resize_for_qwen(((marker, buffer.getvalue()),), 60)

    assert resized[0][0] is marker
    with Image.open(BytesIO(resized[0][1])) as image:
        assert image.size == (60, 40)
