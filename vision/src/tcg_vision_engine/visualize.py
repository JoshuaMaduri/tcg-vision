"""Debug drawing for previews. Never used to produce data sent to the backend."""

from collections.abc import Sequence

import cv2
import numpy as np
import numpy.typing as npt

from tcg_vision_engine.interfaces import Detection

Image = npt.NDArray[np.uint8]
BOX_COLOR = (0, 200, 255)
TEXT_COLOR = (255, 255, 255)


def draw_detections(image: Image, detections: Sequence[Detection]) -> Image:
    """Return a copy of ``image`` with boxes, corner polygons and confidences drawn on it."""
    out = image.copy()
    for det in detections:
        box = det.bounding_box
        p1 = (round(box.x_min), round(box.y_min))
        p2 = (round(box.x_max), round(box.y_max))
        cv2.rectangle(out, p1, p2, BOX_COLOR, 2)
        if len(det.corners_px) >= 3:
            pts = np.array([[round(x), round(y)] for x, y in det.corners_px], dtype=np.int32)
            cv2.polylines(out, [pts], isClosed=True, color=(0, 255, 0), thickness=2)
        label = f"card {det.confidence:.2f}"
        cv2.putText(
            out,
            label,
            (p1[0], max(12, p1[1] - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            TEXT_COLOR,
            1,
            cv2.LINE_AA,
        )
    return out


def draw_status(image: Image, lines: Sequence[str]) -> Image:
    """Overlay status text (FPS, resolution, ...) in the top-left corner, in place."""
    for i, line in enumerate(lines):
        origin = (10, 24 + i * 22)
        cv2.putText(image, line, origin, cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(image, line, origin, cv2.FONT_HERSHEY_SIMPLEX, 0.6, TEXT_COLOR, 1, cv2.LINE_AA)
    return image
