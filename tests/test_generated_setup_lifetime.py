import zipfile
from pathlib import Path

import pytest

from pdm.backend import build_editable, build_wheel
from pdm.backend.exceptions import BuildError


def make_project(tmp_path, monkeypatch, version="1"):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pkg").mkdir(exist_ok=True)
    (tmp_path / "pkg" / "__init__.py").touch()
    set_version(tmp_path, version)


def set_version(tmp_path, version):
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname="fixture"\nversion="{version}"\n'
        "[tool.pdm.build]\nrun-setuptools=true\n",
        encoding="utf-8",
    )


@pytest.mark.parametrize("target", ["wheel", "editable"])
def test_generated_setup_uses_current_build_context(tmp_path, monkeypatch, target):
    make_project(tmp_path, monkeypatch)
    (tmp_path / "pdm_build.py").write_text(
        "def pdm_build_update_setup_kwargs(context, setup_kwargs):\n"
        "    (context.ensure_build_dir() / 'context-version.txt').write_text("
        "context.config.metadata['version'])\n",
        encoding="utf-8",
    )
    build = build_wheel if target == "wheel" else build_editable
    dist = str(tmp_path / "dist")
    for version in ("1", "2"):
        set_version(tmp_path, version)
        artifact = Path(dist) / build(dist)
        with zipfile.ZipFile(artifact) as archive:
            assert archive.read("context-version.txt") == version.encode()
    assert not (tmp_path / "setup.py").exists()


@pytest.mark.parametrize("target", ["wheel", "editable"])
def test_generated_setup_removed_on_failure(tmp_path, monkeypatch, target):
    make_project(tmp_path, monkeypatch)
    (tmp_path / "pdm_build.py").write_text(
        "def pdm_build_update_setup_kwargs(context, setup_kwargs):\n"
        "    raise RuntimeError('deliberate build failure')\n",
        encoding="utf-8",
    )
    build = build_wheel if target == "wheel" else build_editable
    with pytest.raises(BuildError):
        build(str(tmp_path / "dist"))
    assert not (tmp_path / "setup.py").exists()


@pytest.mark.parametrize("target", ["wheel", "editable"])
def test_preexisting_setup_preserved(tmp_path, monkeypatch, target):
    make_project(tmp_path, monkeypatch)
    setup = tmp_path / "setup.py"
    source = "from setuptools import setup\nsetup(name='fixture', version='1')\n"
    setup.write_text(source, encoding="utf-8")
    build = build_wheel if target == "wheel" else build_editable
    build(str(tmp_path / "dist"))
    assert setup.read_text(encoding="utf-8") == source
