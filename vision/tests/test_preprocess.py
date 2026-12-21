import numpy as np
import pytest

from tcg_vision_engine.contracts import BoundingBox
from tcg_vision_engine.interfaces import Detection
from tcg_vision_engine.preprocess import normalize_brightness, resize_long_side
from tcg_vision_engine.visualize import draw_detections, draw_status


def test_resize_long_side_and_map_box_back() -> None:
    image = np.zeros((2160, 3840, 3), dtype=np.uint8)
    resized, scale = resize_long_side(image, 1280)
    assert resized.shape == (720, 1280, 3)
    box = scale.box_to_source(BoundingBox(x_min=100, y_min=50, x_max=200, y_max=150))
    assert (box.x_min, box.y_min, box.x_max, box.y_max) == pytest.approx((300, 150, 600, 450))


def test_resize_never_upscales() -> None:
    image = np.zeros((480, 640, 3), dtype=np.uint8)
    resized, scale = resize_long_side(image, 1280)
    assert resized is image
    assert scale.point_to_source(10, 20) == (10, 20)


def test_normalize_brightness_raises_contrast_of_dark_image() -> None:
    rng = np.random.default_rng(0)
    dark = rng.integers(20, 60, size=(200, 200, 3), dtype=np.uint8)
    out = normalize_brightness(dark)
    assert out.shape == dark.shape and out.dtype == np.uint8
    assert out.std() > dark.std()


def test_drawing_does_not_mutate_input_and_marks_pixels() -> None:
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    det = Detection(
        bounding_box=BoundingBox(x_min=10, y_min=10, x_max=60, y_max=80),
        corners_px=[(10, 10), (60, 10), (60, 80), (10, 80)],
        confidence=0.87,
    )
    out = draw_detections(image, [det])
    assert image.sum() == 0
    assert out.sum() > 0
    status = draw_status(np.zeros((100, 300, 3), dtype=np.uint8), ["fps 30"])
    assert status.sum() > 0
