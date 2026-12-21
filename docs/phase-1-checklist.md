# Phase 1 checklist: camera capture and card detection

**Deliverable:** the camera reliably detects cards and shows bounding boxes, with measured
precision and recall.

**Out of scope:** recognition (Phase 2), tracking and calibration (Phase 3), game state, and
backend endpoints for observations.

Phase 0 approved 2026-12-17. Work is on branch `phase-1/camera-capture`.

## 1.0 Decisions needed before starting

- [ ] Confirm the camera for the prototype (an existing webcam or phone is fine; **no purchases
      without approval**). Record the model, resolution and mount height in `docs/hardware.md`.
- [x] Dataset storage location outside git: `~/Documents/tcg-vision-data`.
- [ ] Choose an annotation tool (candidates: CVAT self-hosted, Label Studio, Roboflow free tier).
      Hosted tools upload images, so confirm the user is fine with that or use a local tool.
- [ ] Confirm the Ultralytics licence (AGPL-3.0) is acceptable for this project, or pick an
      alternative detector. **This affects how the product can be distributed. Get approval.**

## 1.1 Camera capture (`vision/`)

- [x] Add `opencv-python` and `numpy` dependencies (ADR 0004).
- [x] `OpenCVFrameSource` implementing `FrameSource`: device index, resolution, FPS, exposure
      settings from `VisionSettings`.
- [x] Monotonic frame timestamps and frame index. Estimate dropped frames from timing gaps.
- [x] Report the *actual* negotiated resolution and FPS (cameras silently fall back).
- [x] `FileFrameSource` (video file or image folder) for repeatable tests without a camera.
- [x] CLI: `tcg-vision-engine cameras` (list devices), `tcg-vision-engine preview`.
- [x] Retry failed reads during camera warm-up. A real macOS camera returned 0 frames before this fix.
- [x] Confirm frames from a real camera. 2026-12-21, development Mac, camera index 0, 1920x1080@30
      negotiated: 90 frames, 28.6 fps measured, ~2 dropped (estimated), 7.7 ms mean preprocessing
      (resize only). Short smoke test, not a benchmark.
- [x] Tests: `FileFrameSource` ordering and timestamps, negotiated settings, dropped frames.

## 1.2 Preprocessing

- [x] Optional resize to the model input size, keeping the scale factors to map boxes back.
- [x] Brightness normalisation (CLAHE on the L channel) behind a flag.
- [ ] Measure whether CLAHE helps detection (needs the detector).
- [x] Tests: round trip of box coordinates through resize and scale.

## 1.3 Dataset

- [x] Draft `docs/dataset.md`: capture protocol, class definitions, split policy, licensing.
- [ ] Capture 20–50 distinct physical Yu-Gi-Oh! cards from your own collection
      (self-created imagery only).
- [ ] Vary: position, rotation (0/90/180/270 and arbitrary), lighting (3+ conditions), sleeves
      (none, clear, coloured, matte), backgrounds (playmat, table), partial occlusion (hand,
      other cards), 1 to 10+ cards per frame, face-up and face-down.
- [ ] Single class `trading_card`. Polygon (4-corner) annotation preferred over boxes, because
      corners are needed for perspective correction in Phase 2.
- [ ] Split by **capture session**, not by frame, to avoid near-duplicate leakage. Hold out a
      fixed test set and never train on it.
- [x] `tcg-vision-engine capture` saves photos and a manifest with a version, hash and tags
      (lighting, background, sleeve, occlusion, face state, card count).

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

- [x] Drawing helpers for boxes, corners, confidence and FPS. The preview shows FPS now.
- [ ] Draw detections in the preview once a detector exists.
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
