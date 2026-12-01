"""TrustLens model adapters that emit the shared Evidence contract."""

from .aide import (
    AIDE_CHECKPOINT_SHA256,
    AIDE_SOURCE_COMMIT,
    AideAdapter,
    AideResult,
    AideSubprocessBackend,
)
from .base import AdapterError, AdapterRunContext, validate_evidence_artifacts
from .claim_rag import ClaimRagAdapter, ClaimVerificationPipeline
from .co_spy import (
    CO_SPY_ARTIFACT_SHA256,
    CO_SPY_CLIP_SHA256,
    CO_SPY_FUSION_SHA256,
    CO_SPY_SEMANTIC_SHA256,
    CO_SPY_SOURCE_COMMIT,
    CoSpyAdapter,
    CoSpyResult,
    CoSpySubprocessBackend,
)
from .iml_vit import (
    IML_VIT_CHECKPOINT_SHA256,
    IML_VIT_SOURCE_COMMIT,
    IMLViTAdapter,
    IMLViTResult,
    IMLViTSubprocessBackend,
)
from .mediapipe_face import (
    MEDIAPIPE_FACE_LANDMARKER_SHA256,
    MediaPipeFaceAdapter,
    MediaPipeFaceBackend,
    MediaPipePairResult,
)
from .ppocr import (
    OCRDetection,
    OCRResult,
    PaddleOCRBackend,
    PPOCRAdapter,
)
from .review_forensics import ReviewForensicsAdapter
from .xmodal import (
    CrossModalAdapter,
    CrossModalDecision,
    CrossModalFinding,
    ImagePairSimilarity,
    ImageSimilarity,
    QwenCrossModalReviewer,
    ReviewResult,
    SiglipSimilarityBackend,
    SimilarityResult,
    parse_cross_modal_decision,
)

__all__ = [
    "AIDE_CHECKPOINT_SHA256",
    "AIDE_SOURCE_COMMIT",
    "CO_SPY_ARTIFACT_SHA256",
    "CO_SPY_CLIP_SHA256",
    "CO_SPY_FUSION_SHA256",
    "CO_SPY_SEMANTIC_SHA256",
    "CO_SPY_SOURCE_COMMIT",
    "IML_VIT_CHECKPOINT_SHA256",
    "IML_VIT_SOURCE_COMMIT",
    "MEDIAPIPE_FACE_LANDMARKER_SHA256",
    "AdapterError",
    "AdapterRunContext",
    "AideAdapter",
    "AideResult",
    "AideSubprocessBackend",
    "ClaimRagAdapter",
    "ClaimVerificationPipeline",
    "CoSpyAdapter",
    "CoSpyResult",
    "CoSpySubprocessBackend",
    "CrossModalAdapter",
    "CrossModalDecision",
    "CrossModalFinding",
    "IMLViTAdapter",
    "IMLViTResult",
    "IMLViTSubprocessBackend",
    "ImagePairSimilarity",
    "ImageSimilarity",
    "MediaPipeFaceAdapter",
    "MediaPipeFaceBackend",
    "MediaPipePairResult",
    "OCRDetection",
    "OCRResult",
    "PPOCRAdapter",
    "PaddleOCRBackend",
    "QwenCrossModalReviewer",
    "ReviewForensicsAdapter",
    "ReviewResult",
    "SiglipSimilarityBackend",
    "SimilarityResult",
    "parse_cross_modal_decision",
    "validate_evidence_artifacts",
]
