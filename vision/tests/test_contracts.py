from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from tcg_vision_engine.contracts import (
    BoundingBox,
    CardObservation,
    CardPosition,
    RecognitionCandidate,
    RecognitionResult,
    RecognitionStatus,
)

CANDIDATE = RecognitionCandidate(catalog_card_id="c1", card_name="Card One", similarity=0.71)


def _observation(**overrides: object) -> CardObservation:
    data: dict[str, object] = {
        "camera_id": "cam-1",
        "frame_index": 0,
        "observed_at": datetime.now(UTC),
        "detection_confidence": 0.9,
        "bounding_box": BoundingBox(x_min=0, y_min=0, x_max=10, y_max=20),
    }
    data.update(overrides)
    return CardObservation.model_validate(data)


def test_default_recognition_is_unknown_without_identity() -> None:
    obs = _observation()
    assert obs.recognition.status is RecognitionStatus.UNKNOWN
    assert obs.recognition.catalog_card_id is None


def test_unknown_may_carry_candidates_but_no_identity() -> None:
    result = RecognitionResult.unknown([CANDIDATE])
    assert result.candidates == [CANDIDATE]
    with pytest.raises(ValidationError, match="must not carry"):
        RecognitionResult(status=RecognitionStatus.UNKNOWN, catalog_card_id="c1")


@pytest.mark.parametrize(
    "status", [RecognitionStatus.HIGH_CONFIDENCE, RecognitionStatus.NEEDS_REVIEW]
)
def test_machine_recognition_requires_identity_and_score(status: RecognitionStatus) -> None:
    with pytest.raises(ValidationError, match="requires a catalog_card_id"):
        RecognitionResult(status=status)
    with pytest.raises(ValidationError, match="similarity"):
        RecognitionResult(status=status, catalog_card_id="c1", card_name="Card One")
    ok = RecognitionResult(status=status, catalog_card_id="c1", card_name="x", similarity=0.9)
    assert ok.similarity == 0.9


@pytest.mark.parametrize("value", [-0.01, 1.01])
def test_confidence_must_be_in_unit_range(value: float) -> None:
    with pytest.raises(ValidationError):
        _observation(detection_confidence=value)


def test_observed_at_must_be_timezone_aware() -> None:
    with pytest.raises(ValidationError):
        _observation(observed_at=datetime(2026, 1, 1))


def test_bounding_box_must_be_ordered() -> None:
    with pytest.raises(ValidationError, match="greater than min"):
        BoundingBox(x_min=10, y_min=0, x_max=5, y_max=20)


@pytest.mark.parametrize("rotation", [-1.0, 360.0])
def test_rotation_range(rotation: float) -> None:
    with pytest.raises(ValidationError):
        CardPosition(
            center_x=0.5,
            center_y=0.5,
            width=0.1,
            height=0.15,
            rotation=rotation,
            polygon=[(0, 0), (1, 0), (1, 1), (0, 1)],
        )


def test_contracts_are_immutable_and_strict() -> None:
    obs = _observation()
    with pytest.raises(ValidationError):
        obs.frame_index = 3  # type: ignore[misc]
    with pytest.raises(ValidationError, match="Extra inputs"):
        _observation(card_name="smuggled")


def test_round_trip_json() -> None:
    obs = _observation(tracking_id=4)
    assert CardObservation.model_validate_json(obs.model_dump_json()) == obs
