"""Dataset capture: saves full-resolution photos with tags and a manifest (docs/dataset.md).

Layout under the dataset root::

    <version>/manifest.json
    <version>/images/<session>/<session>_0001.png
"""

import hashlib
import os
import re
from collections.abc import Callable
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal

import cv2
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from tcg_vision_engine.capture import Image
from tcg_vision_engine.interfaces import Frame, FrameSource

_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")


class DatasetError(RuntimeError):
    pass


class Lighting(StrEnum):
    DAYLIGHT = "daylight"
    WARM = "warm"
    COOL = "cool"
    DIM = "dim"


class Background(StrEnum):
    PLAYMAT = "playmat"
    TABLE = "table"


class Sleeve(StrEnum):
    NONE = "none"
    CLEAR = "clear"
    COLOURED = "coloured"
    MATTE = "matte"
    MIXED = "mixed"


class Face(StrEnum):
    UP = "up"
    DOWN = "down"
    MIXED = "mixed"


class Occlusion(StrEnum):
    NONE = "none"
    PARTIAL = "partial"  # something other than a card covers part of a card
    OVERLAP = "overlap"  # card over card


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class ImageTags(_Record):
    """Tags that may change between photos. ``card_count`` 0 is a valid background photo."""

    sleeve: Sleeve = Sleeve.NONE
    face: Face = Face.UP
    occlusion: Occlusion = Occlusion.NONE
    card_count: int = Field(default=1, ge=0)


class SessionRecord(_Record):
    """One camera position and lighting setup. Splits are assigned per session, never per image."""

    camera_id: str
    lighting: Lighting
    background: Background
    split: Literal["train", "val", "test"] | None = None


class ImageRecord(_Record):
    file: str
    sha256: str
    session: str
    captured_at: AwareDatetime
    width: int
    height: int
    tags: ImageTags


class Manifest(_Record):
    dataset_version: str
    sessions: dict[str, SessionRecord] = Field(default_factory=dict)
    images: list[ImageRecord] = Field(default_factory=list)


def _check_name(kind: str, name: str) -> None:
    if not _NAME.fullmatch(name):
        raise DatasetError(
            f"Invalid {kind} name {name!r}: use lowercase letters, digits, '-' and '_'."
        )


class DatasetWriter:
    """Adds photos to one session. Nothing is created on disk until the first save."""

    def __init__(self, root: Path, version: str, session: str, record: SessionRecord) -> None:
        _check_name("dataset version", version)
        _check_name("session", session)
        self.session = session
        self._base = root.expanduser() / version
        self._manifest_path = self._base / "manifest.json"
        self.images_dir = self._base / "images" / session
        self._manifest = self._load(version)
        existing = self._manifest.sessions.get(session)
        if existing is None:
            self._manifest.sessions[session] = record
        elif existing.model_copy(update={"split": None}) != record:
            raise DatasetError(
                f"Session {session!r} already exists with a different camera, lighting or "
                "background. Use a new session name when the setup changes."
            )
        self._next = 1 + max((self._number(p) for p in self.images_dir.glob("*.png")), default=0)

    @staticmethod
    def _number(path: Path) -> int:
        suffix = path.stem.rpartition("_")[2]
        return int(suffix) if suffix.isdecimal() else 0

    def _load(self, version: str) -> Manifest:
        if not self._manifest_path.exists():
            return Manifest(dataset_version=version)
        try:
            return Manifest.model_validate_json(self._manifest_path.read_text("utf-8"))
        except ValidationError as exc:
            raise DatasetError(f"Cannot read {self._manifest_path}: {exc}") from exc

    @property
    def session_count(self) -> int:
        return sum(image.session == self.session for image in self._manifest.images)

    def save(self, image: Image, captured_at: datetime, tags: ImageTags) -> Path:
        ok, encoded = cv2.imencode(".png", image)
        if not ok:
            raise DatasetError("Could not encode the photo as PNG.")
        data = encoded.tobytes()
        path = self.images_dir / f"{self.session}_{self._next:04d}.png"
        record = ImageRecord(
            file=path.relative_to(self._base).as_posix(),
            sha256=hashlib.sha256(data).hexdigest(),
            session=self.session,
            captured_at=captured_at,
            width=image.shape[1],
            height=image.shape[0],
            tags=tags.model_copy(),
        )
        try:
            self.images_dir.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as file:  # never overwrite an existing photo
                file.write(data)
            self._next += 1
            self._manifest.images.append(record)
            self._write_manifest()
        except OSError as exc:
            raise DatasetError(f"Could not save to {self._base}: {exc}") from exc
        return path

    def _write_manifest(self) -> None:
        # Replace atomically so an interrupted save cannot leave a half-written manifest.
        temporary = self._manifest_path.with_suffix(".json.tmp")
        temporary.write_text(self._manifest.model_dump_json(indent=2) + "\n", "utf-8")
        os.replace(temporary, self._manifest_path)


def _next_value[E: StrEnum](value: E) -> E:
    members = list(type(value))
    return members[(members.index(value) + 1) % len(members)]


def run_capture(
    source: FrameSource,
    writer: DatasetWriter,
    tags: ImageTags,
    show: Callable[[Frame, ImageTags, int], str],
    notify: Callable[[str], None] = print,
) -> int:
    """Run the interactive loop. ``show`` displays a frame and returns the key pressed, or ''."""
    saved = 0
    for frame in source.frames():
        key = show(frame, tags, writer.session_count)
        if key == "q":
            break
        if key == " ":
            path = writer.save(frame.image, frame.captured_at, tags)
            saved += 1
            notify(f"saved {path.name}")
        elif key == "s":
            tags.sleeve = _next_value(tags.sleeve)
        elif key == "f":
            tags.face = _next_value(tags.face)
        elif key == "o":
            tags.occlusion = _next_value(tags.occlusion)
        elif key in ("+", "="):
            tags.card_count += 1
        elif key == "-":
            tags.card_count = max(0, tags.card_count - 1)
    return saved
