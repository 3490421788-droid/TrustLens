"""Deterministic review clustering and explainable behavioral statistics."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from datetime import timedelta, timezone
from html import escape
from typing import Protocol

import numpy as np
from pydantic import Field

from src.schemas.case import Comment
from src.schemas.common import NonEmptyStr, StrictModel


class ReviewEmbeddingBackend(Protocol):
    revision: str

    def encode(self, texts: list[str]) -> np.ndarray: ...


class ReviewClusterBackend(Protocol):
    revision: str

    def labels(self, embeddings: np.ndarray) -> tuple[int, ...]: ...


class ReviewCluster(StrictModel):
    cluster_id: NonEmptyStr
    comment_ids: tuple[NonEmptyStr, ...] = Field(min_length=2)
    mean_similarity: float = Field(strict=True, ge=-1.0, le=1.0)


class ReviewRatingBucket(StrictModel):
    rating: float = Field(strict=True, ge=0.0, le=5.0)
    count: int = Field(strict=True, ge=1)


class ReviewTimeBucket(StrictModel):
    hour_start: NonEmptyStr
    count: int = Field(strict=True, ge=1)


class ReviewForensicsResult(StrictModel):
    comment_count: int = Field(strict=True, ge=1)
    clusters: tuple[ReviewCluster, ...]
    noise_comment_ids: tuple[NonEmptyStr, ...]
    suspicious_comment_ids: tuple[NonEmptyStr, ...]
    duplicate_comment_ids: tuple[NonEmptyStr, ...] = ()
    localization_policy: NonEmptyStr = "review_localization_v3_observable_repetition"
    duplicate_ratio: float = Field(strict=True, ge=0.0, le=1.0)
    max_cluster_ratio: float = Field(strict=True, ge=0.0, le=1.0)
    timestamp_coverage: float = Field(strict=True, ge=0.0, le=1.0)
    burst_window_minutes: int = Field(strict=True, ge=1)
    burst_comment_ids: tuple[NonEmptyStr, ...]
    burst_ratio: float | None = Field(default=None, strict=True, ge=0.0, le=1.0)
    time_buckets: tuple[ReviewTimeBucket, ...]
    rating_coverage: float = Field(strict=True, ge=0.0, le=1.0)
    rating_mean: float | None = None
    rating_std: float | None = None
    rating_concentration: float | None = Field(
        default=None, strict=True, ge=0.0, le=1.0
    )
    rating_buckets: tuple[ReviewRatingBucket, ...]
    account_coverage: float = Field(strict=True, ge=0.0, le=1.0)
    raw_score: float = Field(strict=True, ge=0.0, le=1.0)
    risk_score: float = Field(strict=True, ge=0.0, le=1.0)
    evidence_strength: NonEmptyStr
    input_quality: NonEmptyStr
    limitations: tuple[NonEmptyStr, ...]


_WHITESPACE = re.compile(r"\s+")
_REPEATED_PUNCTUATION = re.compile(r"([!！?？。,.，])\1+")


def normalize_review_text(text: str) -> str:
    """Normalize analysis text while leaving the Case comment untouched."""
    normalized = unicodedata.normalize("NFKC", text)
    normalized = _WHITESPACE.sub(" ", normalized).strip()
    return _REPEATED_PUNCTUATION.sub(r"\1", normalized)


def _normalized_embeddings(values: np.ndarray, expected_rows: int) -> np.ndarray:
    matrix = np.asarray(values, dtype=np.float32)
    if matrix.ndim != 2 or matrix.shape[0] != expected_rows or matrix.shape[1] < 1:
        raise ValueError("REVIEW_EMBEDDING_SHAPE_MISMATCH")
    if not np.isfinite(matrix).all():
        raise ValueError("REVIEW_EMBEDDING_NONFINITE")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if np.any(norms <= 0.0):
        raise ValueError("REVIEW_EMBEDDING_ZERO_NORM")
    return matrix / norms


def _mean_pair_similarity(matrix: np.ndarray, indexes: list[int]) -> float:
    if len(indexes) < 2:
        return 1.0
    selected = matrix[indexes]
    similarity = selected @ selected.T
    upper = similarity[np.triu_indices(len(indexes), k=1)]
    return float(np.clip(np.mean(upper), -1.0, 1.0))


def _canonical_clusters(
    comments: tuple[Comment, ...], labels: tuple[int, ...], embeddings: np.ndarray
) -> tuple[tuple[ReviewCluster, ...], tuple[str, ...]]:
    if len(labels) != len(comments):
        raise ValueError("REVIEW_CLUSTER_LABEL_COUNT_MISMATCH")
    grouped: dict[int, list[int]] = {}
    noise: list[str] = []
    for index, label in enumerate(labels):
        if label < 0:
            noise.append(comments[index].comment_id)
        else:
            grouped.setdefault(label, []).append(index)
    groups = [indexes for indexes in grouped.values() if len(indexes) >= 2]
    groups.sort(
        key=lambda indexes: tuple(sorted(comments[i].comment_id for i in indexes))
    )
    clusters = tuple(
        ReviewCluster(
            cluster_id=f"review_cluster_{position:03d}",
            comment_ids=tuple(sorted(comments[i].comment_id for i in indexes)),
            mean_similarity=_mean_pair_similarity(embeddings, indexes),
        )
        for position, indexes in enumerate(groups, start=1)
    )
    clustered_ids = {item for cluster in clusters for item in cluster.comment_ids}
    noise.extend(
        comment.comment_id
        for comment in comments
        if comment.comment_id not in clustered_ids and comment.comment_id not in noise
    )
    return clusters, tuple(sorted(noise))


def _time_statistics(
    comments: tuple[Comment, ...], window_minutes: int
) -> tuple[float, tuple[str, ...], float | None, tuple[ReviewTimeBucket, ...]]:
    target_timezone = timezone(timedelta(hours=8))
    available = sorted(
        (
            comment.timestamp.astimezone(target_timezone),
            comment.comment_id,
        )
        for comment in comments
        if comment.timestamp is not None
    )
    coverage = len(available) / len(comments)
    histogram = Counter(
        timestamp.replace(minute=0, second=0, microsecond=0).isoformat()
        for timestamp, _ in available
    )
    buckets = tuple(
        ReviewTimeBucket(hour_start=hour, count=count)
        for hour, count in sorted(histogram.items())
    )
    if len(available) < 2:
        return coverage, tuple(comment_id for _, comment_id in available), None, buckets
    window = timedelta(minutes=window_minutes)
    best: tuple[int, tuple[str, ...], object] | None = None
    right = 0
    for left, (start, _) in enumerate(available):
        right = max(right, left)
        while right < len(available) and available[right][0] - start <= window:
            right += 1
        ids = tuple(sorted(comment_id for _, comment_id in available[left:right]))
        candidate = (len(ids), ids, start)
        if (
            best is None
            or candidate[0] > best[0]
            or (
                candidate[0] == best[0]
                and (candidate[2], candidate[1]) < (best[2], best[1])
            )
        ):
            best = candidate
    assert best is not None
    return coverage, best[1], best[0] / len(available), buckets


def _rating_statistics(
    comments: tuple[Comment, ...],
) -> tuple[
    float,
    float | None,
    float | None,
    float | None,
    tuple[ReviewRatingBucket, ...],
]:
    ratings = [comment.rating for comment in comments if comment.rating is not None]
    coverage = len(ratings) / len(comments)
    if not ratings:
        return coverage, None, None, None, ()
    counts = Counter(ratings)
    buckets = tuple(
        ReviewRatingBucket(rating=float(rating), count=count)
        for rating, count in sorted(counts.items())
    )
    values = np.asarray(ratings, dtype=np.float64)
    return (
        coverage,
        float(np.mean(values)),
        float(np.std(values)),
        max(counts.values()) / len(ratings),
        buckets,
    )


class ReviewForensicsAnalyzer:
    """Analyze one Case comment collection without inventing missing behavior data."""

    def __init__(
        self,
        embedding_backend: ReviewEmbeddingBackend,
        cluster_backend: ReviewClusterBackend,
        *,
        burst_window_minutes: int = 60,
    ) -> None:
        if burst_window_minutes < 1:
            raise ValueError("burst_window_minutes must be positive")
        self.embedding_backend = embedding_backend
        self.cluster_backend = cluster_backend
        self.burst_window_minutes = burst_window_minutes

    def analyze(self, comments: tuple[Comment, ...]) -> ReviewForensicsResult:
        if not comments:
            raise ValueError("REVIEW_COMMENTS_MISSING")
        normalized = [normalize_review_text(comment.text) for comment in comments]
        embeddings = _normalized_embeddings(
            self.embedding_backend.encode(normalized), len(comments)
        )
        labels = self.cluster_backend.labels(embeddings)
        clusters, noise = _canonical_clusters(comments, labels, embeddings)
        duplicate_ratio = (len(comments) - len(set(normalized))) / len(comments)
        max_cluster_ratio = max(
            (len(cluster.comment_ids) / len(comments) for cluster in clusters),
            default=0.0,
        )
        timestamp_coverage, burst_ids, burst_ratio, time_buckets = _time_statistics(
            comments, self.burst_window_minutes
        )
        (
            rating_coverage,
            rating_mean,
            rating_std,
            rating_concentration,
            rating_buckets,
        ) = _rating_statistics(comments)
        account_coverage = sum(
            comment.account_id_hash is not None for comment in comments
        ) / len(comments)
        time_signal = burst_ratio if burst_ratio is not None else 0.0
        rating_signal = (
            rating_concentration if rating_concentration is not None else 0.0
        )
        raw_score = min(
            1.0,
            0.55 * max_cluster_ratio
            + 0.20 * duplicate_ratio
            + 0.15 * time_signal
            + 0.10 * rating_signal,
        )
        behavior_complete = timestamp_coverage == 1.0 and account_coverage == 1.0
        text_counts = Counter(normalized)
        duplicate_ids = tuple(
            sorted(
                comment.comment_id
                for comment, text in zip(comments, normalized, strict=True)
                if text_counts[text] > 1
            )
        )
        # Field presence is not behavioral anomaly evidence. Keep semantic/time
        # statistics available, but localize only observable text repetition.
        suspicious_ids = duplicate_ids
        risk_score = raw_score if behavior_complete else min(raw_score, 0.30)
        limitations = [
            "当前为未校准排序信号，不能单独断定评论虚假或账号协同。",
            "时间集中度只与本 Case 内评论比较，没有平台历史基线。",
            "语义簇表示主题相近；重复文字也不能单独证明水军或虚假评论。",
            "当前定位仅覆盖规范化重复文字；近义改写与账号协同行为尚未判定，可能漏检。",
        ]
        if timestamp_coverage < 1.0:
            limitations.append("部分评论缺少时间字段，时间信号不完整。")
        if account_coverage < 1.0:
            limitations.append("部分评论缺少账号哈希，风险贡献上限为 0.30。")
        if rating_coverage < 1.0:
            limitations.append("部分评论缺少评分，评分统计不完整。")
        evidence_strength = (
            "high" if risk_score >= 0.65 else "medium" if risk_score >= 0.35 else "low"
        )
        input_quality = "acceptable" if behavior_complete else "degraded"
        return ReviewForensicsResult(
            comment_count=len(comments),
            clusters=clusters,
            noise_comment_ids=noise,
            suspicious_comment_ids=suspicious_ids,
            duplicate_comment_ids=duplicate_ids,
            duplicate_ratio=float(duplicate_ratio),
            max_cluster_ratio=float(max_cluster_ratio),
            timestamp_coverage=float(timestamp_coverage),
            burst_window_minutes=self.burst_window_minutes,
            burst_comment_ids=burst_ids,
            burst_ratio=burst_ratio,
            time_buckets=time_buckets,
            rating_coverage=float(rating_coverage),
            rating_mean=rating_mean,
            rating_std=rating_std,
            rating_concentration=rating_concentration,
            rating_buckets=rating_buckets,
            account_coverage=float(account_coverage),
            raw_score=float(raw_score),
            risk_score=float(risk_score),
            evidence_strength=evidence_strength,
            input_quality=input_quality,
            limitations=tuple(limitations),
        )


class HDBSCANClusterBackend:
    """Locked, CPU HDBSCAN configuration for normalized BGE embeddings."""

    revision = (
        "hdbscan==0.8.44:min_cluster_size=2:min_samples=1:"
        "metric=euclidean:cluster_selection=eom"
    )

    def labels(self, embeddings: np.ndarray) -> tuple[int, ...]:
        if len(embeddings) < 2:
            return (-1,) * len(embeddings)
        import hdbscan  # type: ignore[import-untyped]

        model = hdbscan.HDBSCAN(
            min_cluster_size=2,
            min_samples=1,
            metric="euclidean",
            cluster_selection_method="eom",
            allow_single_cluster=True,
        )
        return tuple(int(value) for value in model.fit_predict(embeddings))


def render_timeline_svg(result: ReviewForensicsResult) -> bytes:
    """Render a deterministic hourly count chart without external font assets."""
    width, height = 640, 240
    margin_left, margin_bottom, margin_top = 48, 38, 24
    plot_width = width - margin_left - 20
    plot_height = height - margin_top - margin_bottom
    buckets = result.time_buckets
    bars: list[str] = []
    labels: list[str] = []
    if buckets:
        maximum = max(bucket.count for bucket in buckets)
        slot = plot_width / len(buckets)
        for index, bucket in enumerate(buckets):
            bar_height = plot_height * bucket.count / maximum
            x = margin_left + index * slot + slot * 0.15
            y = margin_top + plot_height - bar_height
            bars.append(
                f'<rect x="{x:.2f}" y="{y:.2f}" width="{slot * 0.7:.2f}" '
                f'height="{bar_height:.2f}" fill="#4f46e5" />'
            )
            label = escape(bucket.hour_start[5:16])
            labels.append(
                f'<text x="{x + slot * 0.35:.2f}" y="{height - 18}" '
                f'text-anchor="middle" font-size="9">{label}</text>'
            )
    else:
        bars.append(
            '<text x="320" y="120" text-anchor="middle" font-size="14">'
            "No timestamp data</text>"
        )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        '<rect width="100%" height="100%" fill="white" />'
        '<text x="20" y="18" font-size="13">Review count by UTC+8 hour</text>'
        f'<line x1="{margin_left}" y1="{margin_top + plot_height}" '
        f'x2="{margin_left + plot_width}" y2="{margin_top + plot_height}" '
        'stroke="#111827" />' + "".join(bars) + "".join(labels) + "</svg>\n"
    )
    return svg.encode("utf-8")
