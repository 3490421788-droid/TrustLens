from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from src.review_forensics import (
    HDBSCANClusterBackend,
    ReviewForensicsAnalyzer,
    normalize_review_text,
    render_timeline_svg,
)
from src.schemas.case import Comment


class StaticEmbeddingBackend:
    revision = "embedding-fixture"

    def __init__(self, values: np.ndarray) -> None:
        self.values = values

    def encode(self, texts: list[str]) -> np.ndarray:
        assert texts
        return self.values


class StaticClusterBackend:
    revision = "cluster-fixture"

    def __init__(self, labels: tuple[int, ...]) -> None:
        self._labels = labels

    def labels(self, embeddings: np.ndarray) -> tuple[int, ...]:
        assert len(embeddings) == len(self._labels)
        return self._labels


def _comment(
    index: int,
    text: str,
    *,
    timestamp: datetime | None,
    rating: float | None = 5.0,
    account: bool = True,
) -> Comment:
    return Comment.model_validate(
        {
            "comment_id": f"comment_{index:04d}",
            "text": text,
            "timestamp": timestamp,
            "rating": rating,
            "account_id_hash": f"sha256:{index:064x}" if account else None,
        }
    )


def test_normalize_review_text_preserves_meaningful_characters() -> None:
    original = "  真 的   很好用！！！🙂  "

    normalized = normalize_review_text(original)

    assert normalized == "真 的 很好用!🙂"
    assert original == "  真 的   很好用！！！🙂  "


def test_analyzer_emits_traceable_clusters_time_and_rating_statistics() -> None:
    start = datetime(2026, 8, 9, 12, 0, tzinfo=timezone.utc)
    comments = tuple(
        _comment(index, text, timestamp=start + timedelta(minutes=index * 5))
        for index, text in enumerate(
            ("真的很好用", "确实很好用", "非常好用", "包装完整"), start=1
        )
    )
    embeddings = np.asarray(
        [[1.0, 0.0], [0.99, 0.01], [0.98, 0.02], [0.0, 1.0]],
        dtype=np.float32,
    )
    analyzer = ReviewForensicsAnalyzer(
        StaticEmbeddingBackend(embeddings), StaticClusterBackend((8, 8, 8, -1))
    )

    result = analyzer.analyze(comments)

    assert result.comment_count == 4
    assert len(result.clusters) == 1
    assert result.clusters[0].cluster_id == "review_cluster_001"
    assert result.clusters[0].comment_ids == (
        "comment_0001",
        "comment_0002",
        "comment_0003",
    )
    assert result.noise_comment_ids == ("comment_0004",)
    assert result.suspicious_comment_ids == ()
    assert result.max_cluster_ratio == 0.75
    assert result.timestamp_coverage == 1.0
    assert result.burst_ratio == 1.0
    assert result.rating_mean == 5.0
    assert result.rating_concentration == 1.0
    assert result.account_coverage == 1.0
    assert result.risk_score > 0.65
    assert result.evidence_strength == "high"
    assert result.input_quality == "acceptable"
    assert render_timeline_svg(result).startswith(b"<svg")


def test_missing_behavior_fields_do_not_become_risk_evidence() -> None:
    comments = (
        _comment(1, "同款模板", timestamp=None, rating=None, account=False),
        _comment(2, "同款模板", timestamp=None, rating=None, account=False),
        _comment(3, "同款模板", timestamp=None, rating=None, account=False),
    )
    analyzer = ReviewForensicsAnalyzer(
        StaticEmbeddingBackend(np.ones((3, 2), dtype=np.float32)),
        StaticClusterBackend((0, 0, 0)),
    )

    result = analyzer.analyze(comments)

    assert result.raw_score > 0.30
    assert result.risk_score == 0.30
    assert result.timestamp_coverage == 0.0
    assert result.burst_ratio is None
    assert result.rating_coverage == 0.0
    assert result.account_coverage == 0.0
    assert result.input_quality == "degraded"
    assert any("上限为 0.30" in item for item in result.limitations)
    assert result.duplicate_comment_ids == result.suspicious_comment_ids
    assert len(result.duplicate_comment_ids) == 3


def test_semantic_similarity_without_behavior_is_not_suspicious_localization() -> None:
    comments = tuple(
        _comment(i, text, timestamp=None, rating=None, account=False)
        for i, text in enumerate(
            ("已经收到还没拆", "到货了尚未开封", "刚拿到还未试用"), 1
        )
    )
    analyzer = ReviewForensicsAnalyzer(
        StaticEmbeddingBackend(np.ones((3, 2), dtype=np.float32)),
        StaticClusterBackend((0, 0, 0)),
    )
    result = analyzer.analyze(comments)
    assert len(result.clusters) == 1
    assert result.suspicious_comment_ids == ()
    assert result.duplicate_comment_ids == ()
    assert result.localization_policy == "review_localization_v3_observable_repetition"


def test_duplicate_noise_comments_still_have_traceable_signal() -> None:
    comments = tuple(
        _comment(i, "同一段文字", timestamp=None, account=False) for i in range(1, 4)
    )
    analyzer = ReviewForensicsAnalyzer(
        StaticEmbeddingBackend(np.ones((3, 2), dtype=np.float32)),
        StaticClusterBackend((-1, -1, -1)),
    )
    result = analyzer.analyze(comments)
    assert len(result.suspicious_comment_ids) == 3
    assert result.suspicious_comment_ids == result.duplicate_comment_ids


@pytest.mark.parametrize("complete", [False, True])
def test_repetition_localizes_members_without_including_topic_neighbors(
    complete: bool,
) -> None:
    start = datetime(2026, 9, 5, tzinfo=timezone.utc) if complete else None
    comments = tuple(
        _comment(i, text, timestamp=start, account=complete)
        for i, text in enumerate(("喜欢这个颜色", "喜欢这个颜色", "这个颜色适合我"), 1)
    )
    analyzer = ReviewForensicsAnalyzer(
        StaticEmbeddingBackend(np.ones((3, 2), dtype=np.float32)),
        StaticClusterBackend((0, 0, 0)),
    )
    result = analyzer.analyze(comments)
    assert result.suspicious_comment_ids == ("comment_0001", "comment_0002")
    assert len(result.clusters[0].comment_ids) == 3
    assert any("可能漏检" in item for item in result.limitations)


@pytest.mark.parametrize(
    "values,code",
    [
        (np.ones((1, 2), dtype=np.float32), "REVIEW_EMBEDDING_SHAPE_MISMATCH"),
        (np.zeros((2, 2), dtype=np.float32), "REVIEW_EMBEDDING_ZERO_NORM"),
        (
            np.asarray([[1.0, 0.0], [np.nan, 1.0]], dtype=np.float32),
            "REVIEW_EMBEDDING_NONFINITE",
        ),
    ],
)
def test_invalid_embedding_output_is_rejected(values: np.ndarray, code: str) -> None:
    comments = (
        _comment(1, "评论一", timestamp=None),
        _comment(2, "评论二", timestamp=None),
    )
    analyzer = ReviewForensicsAnalyzer(
        StaticEmbeddingBackend(values), StaticClusterBackend((0, 0))
    )

    with pytest.raises(ValueError, match=code):
        analyzer.analyze(comments)


def test_hdbscan_backend_returns_one_label_per_embedding() -> None:
    embeddings = np.asarray(
        [[1.0, 0.0], [0.99, 0.01], [0.0, 1.0], [0.01, 0.99]],
        dtype=np.float32,
    )

    labels = HDBSCANClusterBackend().labels(embeddings)

    assert len(labels) == 4
    assert all(isinstance(value, int) for value in labels)


def test_contract_layer_handles_one_thousand_comments() -> None:
    start = datetime(2026, 8, 9, tzinfo=timezone.utc)
    comments = tuple(
        _comment(
            index,
            f"评论模板 {index % 20}",
            timestamp=start + timedelta(minutes=index),
            rating=float(index % 6),
        )
        for index in range(1, 1001)
    )
    embeddings = np.ones((1000, 4), dtype=np.float32)
    labels = tuple(index // 50 for index in range(1000))
    analyzer = ReviewForensicsAnalyzer(
        StaticEmbeddingBackend(embeddings), StaticClusterBackend(labels)
    )

    result = analyzer.analyze(comments)

    assert result.comment_count == 1000
    assert len(result.clusters) == 20
    assert sum(len(cluster.comment_ids) for cluster in result.clusters) == 1000
    assert len(result.time_buckets) == 17
