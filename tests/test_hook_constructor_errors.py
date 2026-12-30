from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

import pytest

from pdm.backend import build_editable, build_sdist, build_wheel
from pdm.backend.wheel import WheelBuilder


class BrokenHook:
    def __init__(self) -> None:
        raise TypeError("hook configuration must be a mapping")

    @staticmethod
    def pdm_build_initialize(context):
        context.config.metadata["description"] = "wrongly initialized"


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n', encoding="utf-8"
    )
    (root / "demo.py").write_text("value = 42\n", encoding="utf-8")
    monkeypatch.chdir(root)
    return root


@pytest.mark.parametrize("build", [build_wheel, build_sdist, build_editable])
def test_hook_constructor_error_is_not_silenced(project, tmp_path, monkeypatch, build):
    ep = Mock()
    ep.load.return_value = BrokenHook
    monkeypatch.setattr("pdm.backend.base.entry_points", Mock(return_value=[ep]))
    target = tmp_path / "dist"
    with pytest.raises(TypeError, match="hook configuration must be a mapping"):
        build(str(target))
    assert not target.exists()


class WorkingHook:
    def pdm_build_update_files(self, context, files):
        injected = context.ensure_build_dir() / "generated.txt"
        injected.write_text("from hook", encoding="utf-8")
        files["generated.txt"] = injected


@pytest.mark.parametrize("hook", [WorkingHook, WorkingHook(), lambda: WorkingHook()])
def test_working_hook_sources_are_unchanged(project, tmp_path, monkeypatch, hook):
    ep = Mock()
    ep.load.return_value = hook
    monkeypatch.setattr("pdm.backend.base.entry_points", Mock(return_value=[ep]))
    target = tmp_path / "dist"
    wheel = build_wheel(str(target))
    with ZipFile(target / wheel) as archive:
        assert archive.read("generated.txt") == b"from hook"


def test_missing_constructor_argument_keeps_original_traceback(project, monkeypatch):
    class RequiresArgument:
        def __init__(self, config):
            self.config = config

    ep = Mock()
    ep.load.return_value = RequiresArgument
    monkeypatch.setattr("pdm.backend.base.entry_points", Mock(return_value=[ep]))
    with pytest.raises(TypeError, match="config"):
        WheelBuilder(Path.cwd())
