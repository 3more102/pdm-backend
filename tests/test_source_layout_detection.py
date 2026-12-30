import zipfile
from pathlib import Path

import pytest

import pdm.backend as api
from pdm.backend.config import BuildConfig


@pytest.mark.parametrize("exclusion", ["src", "src/"])
def test_excluded_src_does_not_hide_flat_package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exclusion: str
) -> None:
    project = tmp_path / "project"
    (project / "flat_pkg").mkdir(parents=True)
    (project / "src" / "other_pkg").mkdir(parents=True)
    (project / "flat_pkg" / "__init__.py").write_text("VALUE = 1\n")
    (project / "src" / "other_pkg" / "__init__.py").write_text("VALUE = 2\n")
    (project / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        f'[tool.pdm.build]\nexcludes = ["{exclusion}"]\n'
    )
    monkeypatch.chdir(project)
    dest = tmp_path / "dist"
    artifact = dest / api.build_wheel(str(dest))
    with zipfile.ZipFile(artifact) as archive:
        assert archive.read("flat_pkg/__init__.py") == b"VALUE = 1\n"
        assert "other_pkg/__init__.py" not in archive.namelist()


@pytest.mark.parametrize(
    "has_src,includes,excludes,expect",
    [
        (True, [], [], "src"),
        (False, [], [], ""),
        (True, ["src/pkg"], [], "src"),
        (False, ["src/pkg"], [], ""),
        (True, [], ["src"], ""),
        (True, [], ["src/"], ""),
        (True, ["src/pkg"], ["src"], ""),
        (True, ["src/pkg"], ["src/"], ""),
        (True, ["root_pkg"], [], ""),
        (True, [], ["src/pkg"], "src"),
    ],
)
def test_default_package_directory_requires_included_src_directory(
    tmp_path: Path,
    has_src: bool,
    includes: list[str],
    excludes: list[str],
    expect: str,
) -> None:
    if has_src:
        (tmp_path / "src").mkdir()
    config = BuildConfig(tmp_path, {"includes": includes, "excludes": excludes})
    assert config.package_dir == expect
    config["package-dir"] = "explicit"
    assert config.package_dir == "explicit"
