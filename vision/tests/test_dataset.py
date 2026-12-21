import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np
import pytest

from tcg_vision_engine import cli
from tcg_vision_engine.capture import FileFrameSource, NegotiatedSettings
from tcg_vision_engine.config import VisionSettings
from tcg_vision_engine.dataset import (
    Background,
    DatasetError,
    DatasetWriter,
    Face,
    ImageTags,
    Lighting,
    Manifest,
    SessionRecord,
    Sleeve,
    run_capture,
)
from tcg_vision_engine.interfaces import Frame

NOW = datetime(2026, 1, 1, tzinfo=UTC)
IMAGE = np.arange(20 * 30 * 3, dtype=np.uint8).reshape(20, 30, 3)


def _record(lighting: Lighting = Lighting.DAYLIGHT) -> SessionRecord:
    return SessionRecord(camera_id="camera-0", lighting=lighting, background=Background.PLAYMAT)


def _writer(root: Path, session: str = "s1") -> DatasetWriter:
    return DatasetWriter(root, "v1", session, _record())


def _manifest(root: Path) -> Manifest:
    return Manifest.model_validate_json((root / "v1" / "manifest.json").read_text())


def test_save_writes_lossless_photo_and_manifest(tmp_path: Path) -> None:
    path = _writer(tmp_path).save(IMAGE, NOW, ImageTags(sleeve=Sleeve.MATTE, card_count=3))
    saved = cv2.imread(str(path))
    assert saved is not None and np.array_equal(saved, IMAGE)
    manifest = _manifest(tmp_path)
    record = manifest.images[0]
    assert record.file == "images/s1/s1_0001.png"
    assert record.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert (record.width, record.height) == (30, 20)
    assert (record.tags.sleeve, record.tags.card_count) == (Sleeve.MATTE, 3)
    assert manifest.sessions["s1"].split is None


def test_nothing_is_created_before_first_save(tmp_path: Path) -> None:
    _writer(tmp_path / "data")
    assert not (tmp_path / "data").exists()


def test_resuming_a_session_continues_numbering(tmp_path: Path) -> None:
    _writer(tmp_path).save(IMAGE, NOW, ImageTags())
    resumed = _writer(tmp_path)
    assert resumed.session_count == 1
    assert resumed.save(IMAGE, NOW, ImageTags()).name == "s1_0002.png"
    _writer(tmp_path, "s2").save(IMAGE, NOW, ImageTags())
    assert [i.session for i in _manifest(tmp_path).images] == ["s1", "s1", "s2"]


def test_resuming_with_a_different_setup_is_rejected(tmp_path: Path) -> None:
    _writer(tmp_path).save(IMAGE, NOW, ImageTags())
    with pytest.raises(DatasetError, match="different camera, lighting or background"):
        DatasetWriter(tmp_path, "v1", "s1", _record(Lighting.DIM))


@pytest.mark.parametrize("name", ["../escape", "a/b", "", "Has Space"])
def test_unsafe_session_names_are_rejected(tmp_path: Path, name: str) -> None:
    with pytest.raises(DatasetError, match="Invalid session name"):
        _writer(tmp_path, name)


def test_corrupt_manifest_is_reported_and_left_alone(tmp_path: Path) -> None:
    path = tmp_path / "v1" / "manifest.json"
    path.parent.mkdir()
    path.write_text("{broken")
    with pytest.raises(DatasetError, match="Cannot read"):
        _writer(tmp_path)
    assert path.read_text() == "{broken"


def test_keys_change_tags_save_and_quit(tmp_path: Path, image_folder: Path) -> None:
    keys = iter(["s", "+", " ", "f", "q"])  # five frames available
    writer = _writer(tmp_path)
    tags = ImageTags()
    saved = run_capture(
        FileFrameSource(image_folder), writer, tags, lambda *_: next(keys), lambda _: None
    )
    assert saved == 1
    record = _manifest(tmp_path).images[0]
    assert (record.tags.sleeve, record.tags.card_count) == (Sleeve.CLEAR, 2)
    assert record.tags.face is Face.UP  # changed only after the photo was saved
    assert tags.face is Face.DOWN


def test_card_count_does_not_go_below_zero(tmp_path: Path, image_folder: Path) -> None:
    tags = ImageTags(card_count=1)
    run_capture(FileFrameSource(image_folder), _writer(tmp_path), tags, lambda *_: "-")
    assert tags.card_count == 0


class FakeCamera:
    negotiated = NegotiatedSettings(30, 20, 30.0)
    closed = False

    def frames(self) -> Iterator[Frame]:
        for index in range(2):
            yield Frame("camera-0", index, NOW, IMAGE)

    def close(self) -> None:
        self.closed = True


def test_capture_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    camera = FakeCamera()
    keys = iter([" ", "q"])
    monkeypatch.setenv("TCG_VISION_DATASET_DIR", str(tmp_path))
    monkeypatch.setattr(cli, "OpenCVFrameSource", lambda _: camera)
    monkeypatch.setattr(cli, "_show_capture", lambda *_: next(keys))
    monkeypatch.setattr(cv2, "destroyAllWindows", lambda: None)
    args = ["capture", "desk-1", "--lighting", "warm", "--background", "table", "--cards", "4"]
    assert cli.main(args) == 0
    assert "1 saved this run, 1 in session desk-1" in capsys.readouterr().out
    manifest = _manifest(tmp_path)
    assert manifest.sessions["desk-1"].lighting is Lighting.WARM
    assert manifest.images[0].tags.card_count == 4
    assert camera.closed


def test_settings_read_repository_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".env").write_text("TCG_VISION_CAMERA_INDEX=7\n")
    (tmp_path / "vision").mkdir()
    monkeypatch.chdir(tmp_path / "vision")
    monkeypatch.setitem(VisionSettings.model_config, "env_file", ("../.env", ".env"))
    assert VisionSettings().camera_index == 7
