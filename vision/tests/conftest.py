from pathlib import Path

import cv2
import numpy as np
import pytest

from tcg_vision_engine.config import VisionSettings


@pytest.fixture(autouse=True)
def _ignore_local_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests independent of the developer's .env."""
    monkeypatch.setitem(VisionSettings.model_config, "env_file", None)


def synthetic_frame(index: int, width: int = 320, height: int = 240) -> np.ndarray:
    """A frame with a white 'card' whose x position encodes the frame index."""
    image = np.full((height, width, 3), 40, dtype=np.uint8)
    x = 10 + index * 5
    cv2.rectangle(image, (x, 60), (x + 59, 145), (255, 255, 255), thickness=-1)
    return image


@pytest.fixture
def image_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "frames"
    folder.mkdir()
    for i in range(5):
        cv2.imwrite(str(folder / f"frame_{i:03d}.png"), synthetic_frame(i))
    (folder / "notes.txt").write_text("ignored")
    return folder


@pytest.fixture
def video_file(tmp_path: Path) -> Path:
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter.fourcc(*"MJPG"), 10.0, (320, 240))
    assert writer.isOpened(), "MJPG writer unavailable in this OpenCV build"
    for i in range(8):
        writer.write(synthetic_frame(i))
    writer.release()
    return path
