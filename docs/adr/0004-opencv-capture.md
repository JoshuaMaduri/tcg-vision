# ADR 0004: OpenCV for capture and preprocessing; detector choice pending

- Status: Accepted (capture). Detector: pending approval.
- Date: 2026-12-17

## Context
Phase 1 needs camera capture, file replay and image preprocessing. The spec names OpenCV and
Ultralytics YOLO. Ultralytics is licensed AGPL-3.0, which can require releasing the source of a
networked product built on it, unless an enterprise licence is bought.

## Decision
- Add `opencv-python` (Apache-2.0) and `numpy` (BSD) to the vision engine now.
- Use the GUI build (`opencv-python`, not `-headless`) so the local preview window works. CI
  installs `libgl1` and `libglib2.0-0` for it.
- Every frame source reports *negotiated* settings, because cameras silently fall back.
- `FileFrameSource` gives deterministic synthetic timestamps so tests and evaluations repeat.
- Do **not** add a detector dependency until its licence is approved. The `CardDetector`
  interface keeps the choice swappable.

## Consequences
- Capture and preprocessing can be built and tested without a detector.
- Detector options to decide between: Ultralytics YOLO (AGPL-3.0 or paid licence), or an
  Apache/MIT-licensed detector (for example RT-DETR implementations or YOLOX), or classical
  OpenCV contour detection as a no-ML baseline.
