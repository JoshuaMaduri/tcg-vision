import json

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
