from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class VisionSettings(BaseSettings):
    # "../.env" is the repository's .env when running from vision/.
    model_config = SettingsConfigDict(
        env_prefix="TCG_VISION_", env_file=("../.env", ".env"), extra="ignore"
    )

    api_url: str = "http://localhost:8000"
    camera_index: int = Field(default=0, ge=0)
    capture_width: int = Field(default=1920, gt=0)
    capture_height: int = Field(default=1080, gt=0)
    capture_fps: int = Field(default=30, gt=0, le=120)
    target_processing_fps: int = Field(default=10, gt=0, le=60)
    # Manual exposure. None keeps the camera's auto exposure. Values and the "manual" mode flag
    # are driver-specific (V4L2 uses 1 for manual, DirectShow 0.25), so they are configurable.
    exposure: float | None = None
    manual_exposure_mode: float = 1.0
    # How long a live camera may fail reads (warm-up, hiccups) before it is reported as dead.
    read_timeout_s: float = Field(default=3.0, gt=0, le=60)
    # Preprocessing
    model_input_long_side: int = Field(default=1280, gt=0)
    normalize_brightness: bool = False
    # Dataset capture (photos stay outside git)
    dataset_dir: Path = Path("~/Documents/tcg-vision-data")
    dataset_version: str = "v1"
