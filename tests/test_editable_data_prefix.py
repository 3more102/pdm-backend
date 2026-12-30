from pathlib import Path
from zipfile import ZipFile

import pytest

from pdm.backend import build_editable


@pytest.mark.parametrize("package_dir", ["", "src"])
@pytest.mark.parametrize("backend", ["path", "editables"])
def test_editable_retains_data_outside_package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, package_dir: str, backend: str
) -> None:
    monkeypatch.chdir(tmp_path)
    root = tmp_path / package_dir
    pkg = root / "demo"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").touch()
    (pkg / "inside.txt").write_text("inside", encoding="utf-8")
    sibling = root / "demo_data"
    sibling.mkdir()
    (sibling / "outside.txt").write_text("outside", encoding="utf-8")
    (root / "demo.txt").write_text("file", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="demo"\nversion="1.0"\n'
        "[tool.pdm.build]\n"
        f'package-dir="{package_dir}"\neditable-backend="{backend}"\n'
        f'includes=["{pkg.relative_to(tmp_path).as_posix()}", '
        f'"{sibling.relative_to(tmp_path).as_posix()}", '
        f'"{(root / "demo.txt").relative_to(tmp_path).as_posix()}"]\n',
        encoding="utf-8",
    )

    dist = tmp_path / "dist"
    with ZipFile(dist / build_editable(str(dist))) as wheel:
        assert "demo/inside.txt" not in wheel.namelist()
        assert wheel.read("demo_data/outside.txt") == b"outside"
        assert wheel.read("demo.txt") == b"file"
