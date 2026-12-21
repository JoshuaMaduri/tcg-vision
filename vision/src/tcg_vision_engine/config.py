from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class VisionSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TCG_VISION_", env_file=".env", extra="ignore")

    api_url: str = "http://localhost:8000"
    camera_index: int = Field(default=0, ge=0)
    capture_width: int = Field(default=1920, gt=0)
    capture_height: int = Field(default=1080, gt=0)
    capture_fps: int = Field(default=30, gt=0, le=120)
    target_processing_fps: int = Field(default=10, gt=0, le=60)
