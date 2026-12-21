import json
from pathlib import Path

import pytest

from tcg_vision_engine.cli import main


def test_info_reports_settings(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("TCG_VISION_CAMERA_INDEX", "2")
    assert main(["info"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["settings"]["camera_index"] == 2


def test_schema_is_valid_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["schema"]) == 0
    schema = json.loads(capsys.readouterr().out)
    assert schema["title"] == "FrameObservations"


def test_preview_headless_on_image_folder(
    image_folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["preview", str(image_folder), "--headless", "--normalize"]) == 0
    out = capsys.readouterr().out
    report = json.loads(out[out.index("{") :])
    assert report["frames"] == 5
    assert report["negotiated"]["width"] == 320
    assert report["mean_preprocess_ms"] is not None


def test_preview_max_frames(image_folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["preview", str(image_folder), "--headless", "--max-frames", "2"]) == 0
    out = capsys.readouterr().out
    assert json.loads(out[out.index("{") :])["frames"] == 2


def test_preview_missing_source_exits_with_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["preview", "/no/such/clip.mp4", "--headless"]) == 2
    assert "No such file" in capsys.readouterr().err
