"""Frame preprocessing. Every transform that changes geometry returns how to undo it."""

from dataclasses import dataclass

import cv2
import numpy as np
import numpy.typing as npt

from tcg_vision_engine.contracts import BoundingBox

Image = npt.NDArray[np.uint8]


@dataclass(frozen=True)
class ScaleInfo:
    """Maps coordinates in a resized image back to the source image."""

    scale_x: float
    scale_y: float

    def point_to_source(self, x: float, y: float) -> tuple[float, float]:
        return x / self.scale_x, y / self.scale_y

    def box_to_source(self, box: BoundingBox) -> BoundingBox:
        x_min, y_min = self.point_to_source(box.x_min, box.y_min)
        x_max, y_max = self.point_to_source(box.x_max, box.y_max)
        return BoundingBox(x_min=x_min, y_min=y_min, x_max=x_max, y_max=y_max)


def resize_long_side(image: Image, long_side: int) -> tuple[Image, ScaleInfo]:
    """Downscale so the longer side equals ``long_side``. Never upscales."""
    height, width = image.shape[:2]
    factor = long_side / max(height, width)
    if factor >= 1:
        return image, ScaleInfo(1.0, 1.0)
    new_w, new_h = max(1, round(width * factor)), max(1, round(height * factor))
    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return np.asarray(resized, dtype=np.uint8), ScaleInfo(new_w / width, new_h / height)


def normalize_brightness(image: Image, clip_limit: float = 2.0, tile: int = 8) -> Image:
    """Contrast-limited histogram equalisation (CLAHE) on the lightness channel only, so hues
    (which matter for card recognition) are preserved."""
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    lightness, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile, tile))
    merged = cv2.merge((clahe.apply(lightness), a, b))
    return np.asarray(cv2.cvtColor(merged, cv2.COLOR_LAB2BGR), dtype=np.uint8)
