# Phase 1 checklist: camera capture and card detection

**Deliverable:** the camera reliably detects cards and shows bounding boxes, with measured
precision and recall.

**Out of scope:** recognition (Phase 2), tracking and calibration (Phase 3), game state, and
backend endpoints for observations.

Do not start until Phase 0 is approved.

## 1.0 Decisions needed before starting

- [ ] Confirm the camera for the prototype (an existing webcam or phone is fine; **no purchases
      without approval**). Record the model, resolution and mount height in `docs/hardware.md`.
- [ ] Confirm the dataset storage location outside git (local `datasets/` is git-ignored).
- [ ] Choose an annotation tool (candidates: CVAT self-hosted, Label Studio, Roboflow free tier).
      Hosted tools upload images, so confirm the user is fine with that or use a local tool.
- [ ] Confirm the Ultralytics licence (AGPL-3.0) is acceptable for this project, or pick an
      alternative detector. **This affects how the product can be distributed. Get approval.**

## 1.1 Camera capture (`vision/`)

- [ ] Add `opencv-python` and `numpy` dependencies (pin them, and record why in the ADR log).
- [ ] `OpenCVFrameSource` implementing `FrameSource`: device index, resolution, FPS, exposure
      settings from `VisionSettings`.
- [ ] Monotonic frame timestamps and frame index. Detect dropped frames.
- [ ] Report the *actual* negotiated resolution and FPS (cameras silently fall back).
- [ ] `FileFrameSource` (video file or image folder) for repeatable tests without a camera.
- [ ] CLI: `tcg-vision-engine cameras` (list devices), `tcg-vision-engine preview`.
- [ ] Tests: `FileFrameSource` ordering and timestamps. Config validation.

## 1.2 Preprocessing

- [ ] Optional resize to the model input size, keeping the scale factors to map boxes back.
- [ ] Brightness normalisation (CLAHE on the L channel) behind a flag. Measure whether it helps.
- [ ] Tests: round trip of box coordinates through resize and scale.

## 1.3 Dataset

- [ ] Write `docs/dataset.md`: capture protocol, class definitions, split policy, licensing.
- [ ] Capture 20–50 distinct physical Yu-Gi-Oh! cards from your own collection
      (self-created imagery only).
- [ ] Vary: position, rotation (0/90/180/270 and arbitrary), lighting (3+ conditions), sleeves
      (none, clear, coloured, matte), backgrounds (playmat, table), partial occlusion (hand,
      other cards), 1 to 10+ cards per frame, face-up and face-down.
- [ ] Single class `trading_card`. Polygon (4-corner) annotation preferred over boxes, because
      corners are needed for perspective correction in Phase 2.
- [ ] Split by **capture session**, not by frame, to avoid near-duplicate leakage. Hold out a
      fixed test set and never train on it.
- [ ] Dataset manifest with a version, hash and per-image tags (lighting, sleeve, occlusion,
      face state).

## 1.4 Detection model

- [ ] Baseline: run a pretrained YOLO model unmodified and record how well it does, without
      assuming it works.
- [ ] Fine-tune a small YOLO (nano or small, oriented-box or segmentation variant if the corners
      are needed) on the training split.
- [ ] `YoloCardDetector` implementing `CardDetector`, with a `model_version` that includes the
      weights hash.
- [ ] Training script plus config committed. Weights stored outside git and referenced by hash.
- [ ] Tests: the detector adapter maps model output to `Detection` correctly (fixture image,
      tiny model or a mocked model).

## 1.5 Visualisation

- [ ] Preview window draws boxes, corners, confidence and FPS.
- [ ] `--record-annotated` writes debug output to a git-ignored folder, off by default.

## 1.6 Evaluation

- [ ] `evaluate_detection.py`: precision, recall, mAP@0.5 and mAP@0.5:0.95 on the held-out set.
- [ ] **Report each slice separately:** face-up, face-down, partially occluded, overlapping,
      each sleeve type, each lighting condition. No single blended score.
- [ ] Performance: processed FPS and per-stage latency (capture, preprocess, inference) on the
      development machine, with CPU/GPU noted.
- [ ] Save results to `docs/benchmarks/phase-1-detection.md` with the model version, dataset
      version and hardware.
- [ ] Target: ≥95% precision and recall on face-up, unoccluded cards. Report other slices honestly
      even if they are below target.

## 1.7 Phase 1 exit criteria

- [ ] Live preview detects cards with boxes on the development machine.
- [ ] Evaluation report committed with per-slice metrics.
- [ ] All CI jobs green. New code covered by unit tests.
- [ ] Phase report written (completed, files, decisions, tests, results, gaps, limitations,
      next tasks).

## Carried over from Phase 0 (not blocking Phase 1)

- [ ] Authentication and roles (player, spectator, operator, admin). Needed before Phase 5
      exposes any game data.
- [ ] API rate limiting.
- [ ] Redis usage beyond the health check (event fan-out arrives in Phase 5).
- [ ] Contract test between `vision` `FrameObservations` and the backend observation schema
      (Phase 3).
