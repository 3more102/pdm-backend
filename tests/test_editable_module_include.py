from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from pdm.backend.editable import EditableBuilder
from pdm.backend.wheel import WheelBuilder


@pytest.mark.parametrize("source_dir", ["", "src", "modules"])
@pytest.mark.parametrize("pattern", ["wanted.py", "want*.py"])
def test_explicit_single_module_editable_include(
    tmp_path: Path, source_dir: str, pattern: str
) -> None:
    project = tmp_path / "project"
    module_dir = project / source_dir
    module_dir.mkdir(parents=True)
    module = module_dir / "wanted.py"
    module.write_text("VALUE = 1\n", encoding="utf-8")
    (module_dir / "other.py").write_text("VALUE = 2\n", encoding="utf-8")
    include = (Path(source_dir) / pattern).as_posix()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        '[tool.pdm.build]\neditable-backend = "editables"\n'
        f'package-dir = "{source_dir}"\nincludes = ["{include}"]\n',
        encoding="utf-8",
    )

    with WheelBuilder(project) as builder:
        wheel = builder.build(project / "wheel")
    with zipfile.ZipFile(wheel) as archive:
        assert "wanted.py" in archive.namelist()
        assert "other.py" not in archive.namelist()

    with EditableBuilder(project) as builder:
        wheel = builder.build(project / "editable")
    with zipfile.ZipFile(wheel) as archive:
        proxy = archive.read("_editable_impl_demo.py").decode()
        assert proxy.endswith(f"F.map_module('wanted', {str(module.resolve())!r})")
        assert "other" not in proxy
