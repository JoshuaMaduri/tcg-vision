"""Command-line entry point."""

import argparse
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

from tcg_vision_engine import CONTRACT_VERSION, __version__
from tcg_vision_engine.capture import (
    CaptureError,
    FileFrameSource,
    OpenCVFrameSource,
    list_cameras,
)
from tcg_vision_engine.config import VisionSettings
from tcg_vision_engine.contracts import FrameObservations
from tcg_vision_engine.dataset import (
    Background,
    DatasetError,
    DatasetWriter,
    Face,
    ImageTags,
    Lighting,
    Occlusion,
    SessionRecord,
    Sleeve,
    run_capture,
)
from tcg_vision_engine.interfaces import Frame
from tcg_vision_engine.preprocess import normalize_brightness, resize_long_side


def _open_source(source: str, settings: VisionSettings) -> FileFrameSource | OpenCVFrameSource:
    if source.isdigit():
        return OpenCVFrameSource(settings.model_copy(update={"camera_index": int(source)}))
    return FileFrameSource(Path(source), fps=settings.capture_fps)


def _preview(args: argparse.Namespace, settings: VisionSettings) -> int:
    source = _open_source(args.source, settings)
    normalize = args.normalize or settings.normalize_brightness
    neg = source.negotiated
    requested = f"{settings.capture_width}x{settings.capture_height}@{settings.capture_fps}"
    print(f"negotiated {neg.width}x{neg.height}@{neg.fps:.1f} (requested {requested})")
    process_times: list[float] = []
    try:
        for frame in source.frames():
            start = time.perf_counter()
            image, _ = resize_long_side(frame.image, settings.model_input_long_side)
            if normalize:
                image = normalize_brightness(image)
            process_times.append(time.perf_counter() - start)
            if not args.headless:
                import cv2  # imported lazily so headless runs never open a window

                from tcg_vision_engine.visualize import draw_status

                fps = source.stats.measured_fps
                draw_status(
                    image,
                    [
                        f"frame {frame.index}  capture fps {fps:.1f}" if fps else "measuring...",
                        f"dropped~{source.stats.estimated_dropped}  q to quit",
                        "detector: none (pending approval)",
                    ],
                )
                cv2.imshow("tcg-vision preview", image)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            if args.max_frames and frame.index + 1 >= args.max_frames:
                break
    finally:
        source.close()
        if not args.headless:
            import cv2

            cv2.destroyAllWindows()
    stats = source.stats
    mean_ms = 1000 * sum(process_times) / len(process_times) if process_times else None
    report = {
        "frames": stats.frames,
        "measured_capture_fps": stats.measured_fps,
        "estimated_dropped": stats.estimated_dropped,
        "negotiated": asdict(neg),
        "mean_preprocess_ms": mean_ms,
    }
    print(json.dumps(report, indent=2))
    return 0


def _show_capture(frame: Frame, tags: ImageTags, count: int) -> str:
    """Draw the capture window and return the pressed key. The frame itself is not modified."""
    import cv2

    from tcg_vision_engine.visualize import draw_status

    view = resize_long_side(frame.image, 1280)[0].copy()
    draw_status(
        view,
        [
            f"SPACE save   q quit   photos in session: {count}",
            f"[s]leeve: {tags.sleeve}   [f]ace: {tags.face}   [o]cclusion: {tags.occlusion}",
            f"[+/-] cards in view: {tags.card_count}",
        ],
    )
    cv2.imshow("tcg-vision capture", view)
    key = cv2.waitKey(1) & 0xFF
    return "" if key == 0xFF else chr(key)


def _capture(args: argparse.Namespace, settings: VisionSettings) -> int:
    camera_id = f"camera-{args.camera}"
    writer = DatasetWriter(
        settings.dataset_dir,
        settings.dataset_version,
        args.session,
        SessionRecord(camera_id=camera_id, lighting=args.lighting, background=args.background),
    )
    tags = ImageTags(
        sleeve=args.sleeve, face=args.face, occlusion=args.occlusion, card_count=args.cards
    )
    source = OpenCVFrameSource(settings.model_copy(update={"camera_index": args.camera}))
    print(f"camera {source.negotiated.width}x{source.negotiated.height}")
    print(f"saving to {writer.images_dir}")
    try:
        saved = run_capture(source, writer, tags, _show_capture)
    finally:
        source.close()
        import cv2

        cv2.destroyAllWindows()
    print(f"{saved} saved this run, {writer.session_count} in session {args.session}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tcg-vision-engine")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="Show version and effective configuration")
    sub.add_parser("schema", help="Print the JSON schema of the observation contract")
    cams = sub.add_parser("cameras", help="List connected cameras (may prompt for permission)")
    cams.add_argument("--max-index", type=int, default=5)
    prev = sub.add_parser("preview", help="Show frames from a camera index, video or image folder")
    prev.add_argument("source", nargs="?", default="0", help="camera index, video file or folder")
    prev.add_argument(
        "--normalize", action="store_true", help="apply CLAHE brightness normalisation"
    )
    prev.add_argument("--headless", action="store_true", help="no window; print capture stats")
    prev.add_argument(
        "--max-frames", type=int, default=0, help="stop after N frames (0 = no limit)"
    )
    capt = sub.add_parser("capture", help="Take tagged dataset photos with a live camera")
    capt.add_argument("session", help="name for this camera position and lighting, e.g. desk-day-1")
    capt.add_argument("--camera", type=int, default=None, help="camera index")
    capt.add_argument("--lighting", required=True, choices=[v.value for v in Lighting])
    capt.add_argument("--background", required=True, choices=[v.value for v in Background])
    capt.add_argument("--sleeve", default="none", choices=[v.value for v in Sleeve])
    capt.add_argument("--face", default="up", choices=[v.value for v in Face])
    capt.add_argument("--occlusion", default="none", choices=[v.value for v in Occlusion])
    capt.add_argument("--cards", type=int, default=1, help="number of cards in view")
    args = parser.parse_args(argv)
    settings = VisionSettings()
    if args.command == "capture":
        if args.camera is None:
            args.camera = settings.camera_index
        if args.camera < 0 or args.cards < 0:
            parser.error("--camera and --cards must be 0 or more")

    try:
        if args.command == "info":
            info = {
                "version": __version__,
                "contract_version": CONTRACT_VERSION,
                "settings": settings.model_dump(mode="json"),
            }
            print(json.dumps(info, indent=2))
        elif args.command == "schema":
            print(json.dumps(FrameObservations.model_json_schema(), indent=2))
        elif args.command == "cameras":
            found = list_cameras(args.max_index)
            if not found:
                print("No cameras found.")
            for index, neg in found:
                print(f"{index}: {neg.width}x{neg.height} @ {neg.fps:.1f} fps (default mode)")
        elif args.command == "preview":
            return _preview(args, settings)
        elif args.command == "capture":
            return _capture(args, settings)
    except (CaptureError, DatasetError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
