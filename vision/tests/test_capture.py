from datetime import UTC, datetime, timedelta
from itertools import islice
from pathlib import Path

import cv2
import numpy as np
import pytest

from tcg_vision_engine.capture import (
    CaptureError,
    CaptureStats,
    FileFrameSource,
    OpenCVFrameSource,
    list_cameras,
)
from tcg_vision_engine.config import VisionSettings

START = datetime(2026, 1, 1, tzinfo=UTC)


def test_image_folder_frames_are_ordered_and_timestamped(image_folder: Path) -> None:
    source = FileFrameSource(image_folder, fps=10, start=START)
    frames = list(source.frames())
    assert [f.index for f in frames] == [0, 1, 2, 3, 4]  # notes.txt skipped
    assert [f.captured_at for f in frames] == [START + timedelta(seconds=i / 10) for i in range(5)]
    assert source.negotiated.width == 320 and source.negotiated.height == 240
    assert frames[0].image.shape == (240, 320, 3)
    assert source.stats.frames == 5 and source.stats.estimated_dropped == 0


def test_image_folder_order_is_by_name(image_folder: Path) -> None:
    frames = list(FileFrameSource(image_folder).frames())
    # The synthetic card moves right by 5 px per frame; check frame 3 really is file 003.
    row = frames[3].image[100]
    assert int(np.argmax(row[:, 0] > 200)) == 10 + 3 * 5


def test_video_file_frames(video_file: Path) -> None:
    source = FileFrameSource(video_file, start=START)
    frames = list(source.frames())
    source.close()
    assert len(frames) == 8
    assert source.negotiated.fps == pytest.approx(10.0)
    times = [f.captured_at for f in frames]
    assert times == sorted(times) and len(set(times)) == 8


def test_missing_and_empty_sources_raise(tmp_path: Path) -> None:
    with pytest.raises(CaptureError, match="No such file"):
        FileFrameSource(tmp_path / "nope.mp4")
    with pytest.raises(CaptureError, match="No images"):
        FileFrameSource(tmp_path)


def test_stats_estimate_dropped_frames_from_gaps() -> None:
    stats = CaptureStats(expected_fps=10)
    for t in [0.0, 0.1, 0.2, 0.5, 0.6]:  # 0.2 -> 0.5 skips two frames
        stats.record(t)
    assert stats.frames == 5
    assert stats.estimated_dropped == 2
    assert stats.measured_fps == pytest.approx(4 / 0.6)


class FakeCapture:
    """Stands in for cv2.VideoCapture: a camera that silently falls back to 1280x720@15."""

    def __init__(self, frames: int = 3, opened: bool = True, fail_first: int = 0) -> None:
        self.opened = opened
        self.remaining = frames
        self.fail_first = fail_first
        self.reads = 0
        self.requested: dict[int, float] = {}
        self.released = False
        self.actual = {
            cv2.CAP_PROP_FRAME_WIDTH: 1280.0,
            cv2.CAP_PROP_FRAME_HEIGHT: 720.0,
            cv2.CAP_PROP_FPS: 15.0,
        }

    def isOpened(self) -> bool:  # noqa: N802
        return self.opened

    def read(self) -> tuple[bool, np.ndarray | None]:
        self.reads += 1
        if self.fail_first > 0:
            self.fail_first -= 1
            return False, None
        if self.remaining == 0:
            return False, None
        self.remaining -= 1
        return True, np.zeros((720, 1280, 3), dtype=np.uint8)

    def set(self, prop: int, value: float) -> bool:
        self.requested[prop] = value
        return True

    def get(self, prop: int) -> float:
        return self.actual.get(prop, 0.0)

    def release(self) -> None:
        self.released = True


def test_camera_reports_negotiated_not_requested_settings() -> None:
    fake = FakeCapture()
    ticks = iter([0.0, 1 / 15, 2 / 15])
    source = OpenCVFrameSource(
        VisionSettings(capture_width=3840, capture_height=2160, capture_fps=30, exposure=-5),
        capture_factory=lambda _: fake,
        clock=lambda: next(ticks),
        sleep=lambda _: None,
    )
    assert fake.requested[cv2.CAP_PROP_FRAME_WIDTH] == 3840
    assert fake.requested[cv2.CAP_PROP_EXPOSURE] == -5
    assert (source.negotiated.width, source.negotiated.height, source.negotiated.fps) == (
        1280,
        720,
        15.0,
    )
    frames = list(islice(source.frames(), 3))
    assert [f.index for f in frames] == [0, 1, 2]
    assert all(f.camera_id == "camera-0" for f in frames)
    assert source.stats.measured_fps == pytest.approx(15.0)
    source.close()
    assert fake.released


def test_auto_exposure_left_alone_by_default() -> None:
    fake = FakeCapture()
    OpenCVFrameSource(VisionSettings(), capture_factory=lambda _: fake)
    assert cv2.CAP_PROP_EXPOSURE not in fake.requested


def test_unopenable_camera_gives_actionable_error() -> None:
    with pytest.raises(CaptureError, match="camera permission"):
        OpenCVFrameSource(VisionSettings(), capture_factory=lambda _: FakeCapture(opened=False))


def test_list_cameras_releases_every_probe() -> None:
    fakes = {i: FakeCapture(opened=i in (0, 2)) for i in range(4)}
    found = list_cameras(4, capture_factory=lambda i: fakes[i])
    assert [index for index, _ in found] == [0, 2]
    assert all(f.released for f in fakes.values())


def test_camera_warm_up_read_failures_are_retried() -> None:
    # macOS cameras often fail the first reads after opening (seen on real hardware).
    fake = FakeCapture(frames=2, fail_first=10)
    sleeps: list[float] = []
    source = OpenCVFrameSource(
        VisionSettings(read_timeout_s=1.0), capture_factory=lambda _: fake, sleep=sleeps.append
    )
    frames = list(islice(source.frames(), 2))
    assert [f.index for f in frames] == [0, 1]
    assert len(sleeps) == 10


def test_camera_that_never_delivers_frames_raises() -> None:
    fake = FakeCapture(frames=0)
    source = OpenCVFrameSource(
        VisionSettings(read_timeout_s=0.1), capture_factory=lambda _: fake, sleep=lambda _: None
    )
    with pytest.raises(CaptureError, match=r"delivered no frames within 0\.1s"):
        next(source.frames())
    assert fake.reads == 5  # 0.1s / 0.02s retry interval


def test_camera_that_stops_delivering_frames_raises() -> None:
    fake = FakeCapture(frames=2)
    source = OpenCVFrameSource(
        VisionSettings(read_timeout_s=0.1), capture_factory=lambda _: fake, sleep=lambda _: None
    )
    with pytest.raises(CaptureError, match="stopped delivering frames after 2 frames"):
        list(source.frames())
