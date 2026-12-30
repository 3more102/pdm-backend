import shutil
import zipfile

import pytest

from pdm.backend import build_wheel
from pdm.backend.config import Config
from tests import FIXTURES


@pytest.mark.parametrize("explicit", [False, True])
def test_setuptools_excluded_src_package_data(tmp_path, monkeypatch, explicit):
    source = FIXTURES / "projects/demo-cextension-in-src"
    project = tmp_path / "project"
    shutil.copytree(source, project)
    monkeypatch.chdir(project)
    pkg = project / "src/my_package"
    child = pkg / "nested"
    child.mkdir()
    (child / "__init__.py").touch()
    (pkg / "keep.txt").write_text("keep")
    (pkg / "drop.txt").write_text("drop")
    (child / "keep.txt").write_text("nested keep")
    (child / "drop.txt").write_text("nested drop")
    pyproject = project / "pyproject.toml"
    config = pyproject.read_text()
    extra = 'excludes = ["src/my_package/drop.txt", "src/my_package/nested/drop.txt"]\n'
    if explicit:
        extra += 'includes = ["src/my_package"]\n'
    pyproject.write_text(
        config.replace("[tool.pdm.build]\n", "[tool.pdm.build]\n" + extra)
    )
    dist = project / "dist"
    archive_path = dist / build_wheel(str(dist))
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        assert archive.read("my_package/keep.txt") == b"keep"
        assert archive.read("my_package/nested/keep.txt") == b"nested keep"
        assert "my_package/drop.txt" not in names
        assert "my_package/nested/drop.txt" not in names
        assert any(
            p.startswith("my_package/hello.") and p.endswith((".so", ".pyd"))
            for p in names
        )


def test_setuptools_nested_package_relative_patterns(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    child = tmp_path / "src/pkg/nested"
    child.mkdir(parents=True)
    (child / "__init__.py").touch()
    (child.parent / "__init__.py").touch()
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="pkg"\nversion="1"\n[tool.pdm.build]\n'
        'includes=["src/pkg","src/pkg/nested/*.txt"]\n'
        'excludes=["src/pkg/nested/drop.txt"]\n'
    )
    paths = Config.from_pyproject(tmp_path).convert_package_paths()
    assert paths["exclude_package_data"] == {
        "pkg": ["nested/drop.txt"],
        "pkg.nested": ["drop.txt"],
    }
    assert paths["package_data"] == {
        "": ["*"],
        "pkg": ["nested/*.txt"],
        "pkg.nested": ["*.txt"],
    }
