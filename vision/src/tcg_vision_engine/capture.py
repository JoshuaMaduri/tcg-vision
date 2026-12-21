"""Frame sources: live cameras (OpenCV) and recorded files (for repeatable tests and evaluation).

Cameras frequently ignore requested settings and fall back to another resolution or frame rate,
so every source reports the *negotiated* settings it actually delivers.
"""

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np
import numpy.typing as npt

from tcg_vision_engine.config import VisionSettings
from tcg_vision_engine.interfaces import Frame

Image = npt.NDArray[np.uint8]
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
# A gap longer than this multiple of the expected frame interval counts as dropped frames.
DROP_TOLERANCE = 1.5
# Live cameras (notably on macOS) fail reads while warming up or after a hiccup.
READ_RETRY_INTERVAL_S = 0.02


class CaptureError(RuntimeError):
    pass


@dataclass(frozen=True)
class NegotiatedSettings:
    width: int
    height: int
    fps: float


@dataclass
class CaptureStats:
    """Running statistics for a source. ``estimated_dropped`` is inferred from timing gaps."""

    expected_fps: float
    frames: int = 0
    estimated_dropped: int = 0
    _first: float | None = field(default=None, repr=False)
    _last: float | None = field(default=None, repr=False)

    def record(self, monotonic_s: float) -> None:
        if self._last is not None and self.expected_fps > 0:
            interval = 1.0 / self.expected_fps
            gap = monotonic_s - self._last
            if gap > interval * DROP_TOLERANCE:
                self.estimated_dropped += round(gap / interval) - 1
        if self._first is None:
            self._first = monotonic_s
        self._last = monotonic_s
        self.frames += 1

    @property
    def measured_fps(self) -> float | None:
        if self._first is None or self._last is None or self.frames < 2:
            return None
        elapsed = self._last - self._first
        return (self.frames - 1) / elapsed if elapsed > 0 else None


class VideoCaptureLike(Protocol):
    """The subset of ``cv2.VideoCapture`` used here (lets tests inject a fake camera)."""

    def isOpened(self) -> bool: ...  # noqa: N802
    def read(self) -> tuple[bool, Image | None]: ...
    def set(self, prop: int, value: float) -> bool: ...
    def get(self, prop: int) -> float: ...
    def release(self) -> None: ...


def _default_capture_factory(index: int) -> VideoCaptureLike:
    return cv2.VideoCapture(index)  # type: ignore[return-value]


class OpenCVFrameSource:
    """Live camera via OpenCV. Requests settings from ``VisionSettings``, reports what it got."""

    def __init__(
        self,
        settings: VisionSettings,
        camera_id: str | None = None,
        capture_factory: Callable[[int], VideoCaptureLike] = _default_capture_factory,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.camera_id = camera_id or f"camera-{settings.camera_index}"
        self._clock = clock
        self._wall_clock = wall_clock
        self._sleep = sleep
        self._read_timeout_s = settings.read_timeout_s
        self._max_read_attempts = max(1, round(settings.read_timeout_s / READ_RETRY_INTERVAL_S))
        self._cap = capture_factory(settings.camera_index)
        if not self._cap.isOpened():
            raise CaptureError(
                f"Cannot open camera index {settings.camera_index}. Check that it is connected "
                "and that the app running this terminal has camera permission. On macOS the "
                "first attempt always fails while the permission prompt is shown: allow it, "
                "quit and reopen that app (Terminal, iTerm, VS Code, Claude...), then retry. "
                "If no prompt appeared, enable it in System Settings > Privacy & Security > "
                "Camera."
            )
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, settings.capture_width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, settings.capture_height)
        self._cap.set(cv2.CAP_PROP_FPS, settings.capture_fps)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # prefer fresh frames over queued ones
        if settings.exposure is not None:
            self._cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, settings.manual_exposure_mode)
            self._cap.set(cv2.CAP_PROP_EXPOSURE, settings.exposure)
        reported_fps = self._cap.get(cv2.CAP_PROP_FPS)
        self.negotiated = NegotiatedSettings(
            width=int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            height=int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            fps=reported_fps if reported_fps > 0 else float(settings.capture_fps),
        )
        self.stats = CaptureStats(expected_fps=self.negotiated.fps)

    def _read(self) -> Image | None:
        """Read one frame, retrying transient failures for up to ``read_timeout_s``."""
        for attempt in range(self._max_read_attempts):
            ok, image = self._cap.read()
            if ok and image is not None:
                return image
            if attempt + 1 < self._max_read_attempts:
                self._sleep(READ_RETRY_INTERVAL_S)
        return None

    def frames(self) -> Iterator[Frame]:
        index = 0
        while True:
            image = self._read()
            if image is None:
                if index == 0:
                    raise CaptureError(
                        f"Camera {self.camera_id} opened but delivered no frames within "
                        f"{self._read_timeout_s:g}s. Another app may be using it, or the "
                        "camera may need longer to start (raise TCG_VISION_READ_TIMEOUT_S)."
                    )
                raise CaptureError(
                    f"Camera {self.camera_id} stopped delivering frames after {index} frames "
                    f"(no frame for {self._read_timeout_s:g}s). Was it disconnected?"
                )
            self.stats.record(self._clock())
            yield Frame(self.camera_id, index, self._wall_clock(), image)
            index += 1

    def close(self) -> None:
        self._cap.release()


class FileFrameSource:
    """Frames from a video file or a folder of images (sorted by name).

    Timestamps are synthetic and deterministic: ``start + index / fps`` for image folders, and
    ``start + container timestamp`` for videos. This makes test runs reproducible.
    """

    def __init__(
        self,
        path: Path,
        camera_id: str = "file",
        fps: float = 30.0,
        start: datetime | None = None,
    ) -> None:
        if not path.exists():
            raise CaptureError(f"No such file or directory: {path}")
        self.path = path
        self.camera_id = camera_id
        self._start = start or datetime(2000, 1, 1, tzinfo=UTC)
        self._fps = fps
        self._cap: cv2.VideoCapture | None = None
        if path.is_dir():
            self._images = sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
            if not self._images:
                raise CaptureError(f"No images ({', '.join(sorted(IMAGE_SUFFIXES))}) in {path}")
            first = cv2.imread(str(self._images[0]))
            if first is None:
                raise CaptureError(f"Cannot read image {self._images[0]}")
            height, width = first.shape[:2]
        else:
            self._images = []
            self._cap = cv2.VideoCapture(str(path))
            if not self._cap.isOpened():
                raise CaptureError(f"Cannot open video {path}")
            width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            container_fps = self._cap.get(cv2.CAP_PROP_FPS)
            if container_fps > 0:
                self._fps = container_fps
        self.negotiated = NegotiatedSettings(width=width, height=height, fps=self._fps)
        self.stats = CaptureStats(expected_fps=self._fps)

    def frames(self) -> Iterator[Frame]:
        if self._cap is None:
            yield from self._image_frames()
        else:
            yield from self._video_frames(self._cap)

    def _image_frames(self) -> Iterator[Frame]:
        for index, image_path in enumerate(self._images):
            image = cv2.imread(str(image_path))
            if image is None:
                raise CaptureError(f"Cannot read image {image_path}")
            offset = index / self._fps
            self.stats.record(offset)
            yield Frame(self.camera_id, index, self._start + timedelta(seconds=offset), image)

    def _video_frames(self, cap: cv2.VideoCapture) -> Iterator[Frame]:
        index = 0
        while True:
            ok, image = cap.read()
            if not ok or image is None:
                return
            position_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
            # Some backends report 0 for every frame; fall back to the nominal frame rate.
            offset = position_ms / 1000 if position_ms > 0 or index == 0 else index / self._fps
            self.stats.record(offset)
            yield Frame(self.camera_id, index, self._start + timedelta(seconds=offset), image)
            index += 1

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()


def list_cameras(
    max_index: int = 5,
    capture_factory: Callable[[int], VideoCaptureLike] = _default_capture_factory,
) -> list[tuple[int, NegotiatedSettings]]:
    """Probe camera indexes 0..max_index-1. On macOS this may trigger a camera permission prompt."""
    found = []
    for index in range(max_index):
        cap = capture_factory(index)
        try:
            if cap.isOpened():
                found.append(
                    (
                        index,
                        NegotiatedSettings(
                            width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                            height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                            fps=cap.get(cv2.CAP_PROP_FPS),
                        ),
                    )
                )
        finally:
            cap.release()
    return found
