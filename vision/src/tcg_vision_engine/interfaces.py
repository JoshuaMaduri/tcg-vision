"""Pipeline stage interfaces (spec section 4).

Each stage is a Protocol so implementations (a YOLO version, ByteTrack vs BoT-SORT, an embedding
model) can be swapped without touching other stages. Image types are left generic until Phase 1
introduces numpy; ``Frame.image`` will be an ``np.ndarray`` (H x W x 3, BGR).
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from tcg_vision_engine.contracts import BoundingBox, CardPosition, RecognitionResult


@dataclass(frozen=True)
class Frame:
    camera_id: str
    index: int
    captured_at: datetime
    image: Any


@dataclass(frozen=True)
class Detection:
    bounding_box: BoundingBox
    corners_px: Sequence[tuple[float, float]]
    confidence: float


@dataclass(frozen=True)
class TrackedDetection:
    detection: Detection
    tracking_id: int


class FrameSource(Protocol):
    def frames(self) -> Iterator[Frame]: ...
    def close(self) -> None: ...


class CardDetector(Protocol):
    model_version: str

    def detect(self, frame: Frame) -> list[Detection]: ...


class CardRecognizer(Protocol):
    model_version: str

    def recognize(self, card_crop: Any) -> RecognitionResult: ...


class Tracker(Protocol):
    def update(self, frame: Frame, detections: list[Detection]) -> list[TrackedDetection]: ...


class PlaymatProjector(Protocol):
    """Maps image pixels to normalized playmat coordinates using a calibration homography."""

    def project(self, detection: Detection) -> CardPosition | None: ...
