from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path

import pytest

import pdm.backend as api

pytestmark = pytest.mark.usefixtures("fixture_project")


@pytest.mark.parametrize("name", ["demo-module"])
def test_failed_wheel_build_does_not_leave_temporary_archive(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, dist: Path
) -> None:
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    with pytest.raises(ValueError, match="Invalid build number"):
        api.build_wheel(dist.as_posix(), config_settings={"--build-number": "invalid"})
    assert not list(scratch.glob("*.whl"))
    assert not list(dist.glob("*.whl"))


@pytest.mark.parametrize("name", ["demo-module"])
def test_failed_wheel_write_cleans_temporary_archive_and_preserves_previous_wheel(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, dist: Path
) -> None:
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))

    filename = api.build_wheel(dist.as_posix())
    original_bytes = (dist / filename).read_bytes()
    assert not list(scratch.glob("*.whl"))
    with zipfile.ZipFile(dist / filename) as wheel:
        assert wheel.testzip() is None

    from pdm.backend.wheel import WheelBuilder

    write_file = WheelBuilder._add_file_to_zip
    calls = 0

    def fail_after_one(self, zf, rel_path, full_path):
        nonlocal calls
        calls += 1
        if calls > 1:
            raise OSError("simulated write failure")
        return write_file(self, zf, rel_path, full_path)

    monkeypatch.setattr(WheelBuilder, "_add_file_to_zip", fail_after_one)
    with pytest.raises(OSError, match="simulated write failure"):
        api.build_wheel(dist.as_posix())
    assert calls == 2
    assert not list(scratch.glob("*.whl"))
    assert (dist / filename).read_bytes() == original_bytes
