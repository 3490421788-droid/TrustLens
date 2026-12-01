"""API 运行配置。"""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TRUSTLENS_",
        extra="forbid",
    )

    database_url: str = "sqlite+aiosqlite:///./trustlens.db"
    runtime_profile: Literal["local_fixture", "local_fallback"] = "local_fixture"
    data_root: Path = Path("data/cases")
    artifact_root: Path = Path(".")
    replay_root: Path | None = None
    ocr_python: Path = Path(r"/path/to/miniforge3/envs/trustlens-a-py311/python.exe")
    mediapipe_python: Path = Path(r"/path/to/miniforge3/envs/trustlens-mediapipe/python.exe")
    review_python: Path = Path(r"/path/to/miniforge3/envs/trustlens-a-py311/python.exe")
    ocr_detection_model_dir: Path = Path(
        r"/path/to/trustlens/models/paddlex/official_models/PP-OCRv6_medium_det"
    )
    ocr_recognition_model_dir: Path = Path(
        r"/path/to/trustlens/models/paddlex/official_models/PP-OCRv6_medium_rec"
    )
    mediapipe_task_model: Path = Path(
        r"/path/to/trustlens/models/mediapipe-face-landmarker/face_landmarker.task"
    )
    iml_vit_enabled: bool = False
    iml_vit_python: Path = Path(r"/path/to/trustlens/envs/iml-vit/python.exe")
    iml_vit_source_root: Path = Path(r"/path/to/trustlens/model_sources/IML-ViT")
    iml_vit_checkpoint: Path = Path(
        r"/path/to/trustlens/model_cache/iml-vit/iml-vit_checkpoint_casiav2_20231014.pth"
    )
    review_model_dir: Path = Path(r"/path/to/trustlens/models/bge-m3")
    review_device: Literal["cpu", "cuda"] = "cuda"
    rag_enabled: bool = False
    rag_python: Path = Path(r"/path/to/miniforge3/envs/trustlens-a-py311/python.exe")
    rag_kb_root: Path = Path("data/kb")
    rag_model_root: Path = Path(r"/path/to/trustlens/model_cache")
    co_spy_enabled: bool = False
    co_spy_python: Path = Path(r"/path/to/trustlens/envs/co-spy/python.exe")
    co_spy_source_root: Path = Path(r"/path/to/trustlens/model_sources/CO-SPY")
    co_spy_model_root: Path = Path(r"/path/to/trustlens/models/co-spy")
    aide_enabled: bool = False
    aide_python: Path = Path(r"/path/to/trustlens/envs/aide/python.exe")
    aide_source_root: Path = Path(r"/path/to/trustlens/model_sources/AIDE")
    aide_checkpoint: Path = Path(r"/path/to/trustlens/models/aide/progan_train.pth")
    xmodal_enabled: bool = False
    xmodal_python: Path = Path(r"/path/to/miniforge3/envs/trustlens-a-py311/python.exe")
    xmodal_siglip_model: Path = Path(
        r"/path/to/trustlens/model_cache/siglip2-so400m-patch14-384"
    )
    xmodal_qwen_model: Path = Path(r"/path/to/trustlens/model_cache/qwen3.5-4b")
    # Explicit frozen 9B candidate opt-in; default 4B routing is unchanged.
    xmodal_candidate_manifest: Path | None = None
    # Finite demo-session budget; each analysis still permits one generation only.
    xmodal_candidate_analysis_limit: int = Field(default=1, ge=1, le=10)
    real_analysis_timeout_seconds: int = 180
    upload_max_files: int = Field(default=8, ge=1, le=64)
    upload_max_file_bytes: int = Field(default=50 * 1024 * 1024, gt=0)
    upload_max_total_bytes: int = Field(default=150 * 1024 * 1024, gt=0)
    upload_max_case_json_bytes: int = Field(default=1024 * 1024, gt=0)
    upload_max_image_pixels: int = Field(default=40_000_000, gt=0)
    upload_max_compression_ratio: float = Field(default=100.0, gt=1.0)

    @property
    def public_config(self) -> dict[str, str]:
        return {"runtime_profile": self.runtime_profile}
