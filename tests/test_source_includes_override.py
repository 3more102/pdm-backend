from __future__ import annotations

import tarfile
import zipfile
from pathlib import Path

import pytest

import pdm.backend as api


@pytest.mark.parametrize(
    ("setting", "sdist_only"),
    [
        ("", {"tests/sample.txt"}),
        ("source-includes = []", set()),
        ('source-includes = ["extras"]', {"extras/sample.txt"}),
    ],
)
@pytest.mark.parametrize("src", [False, True])
def test_source_includes_override(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    setting: str,
    sdist_only: set[str],
    src: bool,
) -> None:
    project = tmp_path / "project"
    package = project / ("src" if src else "") / "demo"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("VALUE = 42\n")
    for dirname in ("tests", "extras"):
        directory = project / dirname
        directory.mkdir()
        (directory / "sample.txt").write_text(f"{dirname}\n")

    (project / "pyproject.toml").write_text(
        f'[project]\nname = "example"\nversion = "0.1.0"\n[tool.pdm.build]\n{setting}\n'
    )
    monkeypatch.chdir(project)
    dist = tmp_path / "dist"
    wheel = api.build_wheel(str(dist))
    sdist = api.build_sdist(str(dist))
    with zipfile.ZipFile(dist / wheel) as archive:
        assert "demo/__init__.py" in archive.namelist()
        assert not any(
            name.startswith(("tests/", "extras/")) for name in archive.namelist()
        )
    with tarfile.open(dist / sdist) as archive:
        names = {name.split("/", 1)[-1] for name in archive.getnames()}
        module = "src/demo/__init__.py" if src else "demo/__init__.py"
        assert module in names
        assert {
            name for name in names if name.startswith(("tests/", "extras/"))
        } == sdist_only
