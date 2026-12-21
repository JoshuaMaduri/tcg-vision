"""Versioned data contracts emitted by the vision engine (spec sections 6.2 and 6.4).

Coordinate system: *normalized playmat coordinates*. After calibration, (0, 0) is the top-left
playmat corner and (1, 1) the bottom-right, independent of camera resolution. Values slightly
outside [0, 1] are allowed (a card hanging off the mat); zone assignment handles those as
UNKNOWN_ZONE rather than clamping.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Confidence = Annotated[float, Field(ge=0.0, le=1.0)]
Rotation = Annotated[float, Field(ge=0.0, lt=360.0, description="Degrees, clockwise.")]
Point = tuple[float, float]


class _Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RecognitionStatus(StrEnum):
    """CONFIRMED means confirmed by a person (or a future verified rule), never by score alone."""

    CONFIRMED = "CONFIRMED"
    HIGH_CONFIDENCE = "HIGH_CONFIDENCE"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    UNKNOWN = "UNKNOWN"


class BoundingBox(_Contract):
    """Axis-aligned box in source-image pixels (debugging / re-cropping only)."""

    x_min: float
    y_min: float
    x_max: float
    y_max: float

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.x_max <= self.x_min or self.y_max <= self.y_min:
            raise ValueError("bounding box max must be greater than min")
        return self


class CardPosition(_Contract):
    center_x: float
    center_y: float
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    rotation: Rotation
    polygon: list[Point] = Field(min_length=4, description="Card corners, normalized coords.")


class RecognitionCandidate(_Contract):
    catalog_card_id: str
    card_name: str
    similarity: Confidence


class RecognitionResult(_Contract):
    status: RecognitionStatus
    catalog_card_id: str | None = None
    card_name: str | None = None
    similarity: Confidence | None = None
    candidates: list[RecognitionCandidate] = Field(default_factory=list, max_length=10)
    model_version: str | None = None

    @model_validator(mode="after")
    def _no_invented_identities(self) -> Self:
        has_identity = self.catalog_card_id is not None
        if self.status is RecognitionStatus.UNKNOWN and has_identity:
            raise ValueError("UNKNOWN recognition must not carry a card identity")
        if self.status is not RecognitionStatus.UNKNOWN and not has_identity:
            raise ValueError(f"{self.status} recognition requires a catalog_card_id")
        if (
            has_identity
            and self.similarity is None
            and self.status is not RecognitionStatus.CONFIRMED
        ):
            raise ValueError("machine recognitions must report a similarity score")
        return self

    @classmethod
    def unknown(cls, candidates: list[RecognitionCandidate] | None = None) -> "RecognitionResult":
        return cls(status=RecognitionStatus.UNKNOWN, candidates=candidates or [])


class CardObservation(_Contract):
    """One card seen in one processed frame."""

    contract_version: str = "0.1"
    camera_id: str
    frame_index: int = Field(ge=0)
    observed_at: AwareDatetime
    tracking_id: int | None = Field(
        default=None, description="Tracker-local and temporary; NOT a game card instance id."
    )
    detection_confidence: Confidence
    bounding_box: BoundingBox
    position: CardPosition | None = Field(
        default=None, description="None until the camera has a valid playmat calibration."
    )
    recognition: RecognitionResult = Field(default_factory=RecognitionResult.unknown)


class FrameObservations(_Contract):
    """Everything observed in a single frame; the unit sent to the backend."""

    contract_version: str = "0.1"
    camera_id: str
    frame_index: int = Field(ge=0)
    captured_at: datetime
    processed_at: datetime
    observations: list[CardObservation] = Field(default_factory=list)
