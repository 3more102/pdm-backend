from pathlib import Path
from zipfile import ZipFile

import pytest

from pdm.backend import build_editable
from pdm.backend.config import Config


@pytest.mark.parametrize("prefix", ["", "src/"])
@pytest.mark.parametrize("suffix", ["", "/", "/*"])
def test_editable_package_directory_include(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    prefix: str,
    suffix: str,
) -> None:
    include = f"{prefix}pkg{suffix}"
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname='glob-test'\nversion='1.0'\n"
        f"[tool.pdm.build]\neditable-backend='editables'\nincludes=['{include}']\n",
        encoding="utf-8",
    )
    pkg = tmp_path / prefix / "pkg"
    (pkg / "sub").mkdir(parents=True)
    (pkg / "__init__.py").touch()
    (pkg / "sub" / "__init__.py").touch()
    monkeypatch.chdir(tmp_path)
    config = Config.from_pyproject(tmp_path)
    assert sorted(config.convert_package_paths()["packages"]) == ["pkg", "pkg.sub"]
    assert config.build_config.includes == [include]
    dist = tmp_path / "dist"
    dist.mkdir()
    wheel = build_editable(str(dist))
    with ZipFile(dist / wheel) as zf:
        proxy = zf.read("_editable_impl_glob_test.py").decode()
        assert f"F.map_module('pkg', {str(pkg / '__init__.py')!r})" in proxy
        assert "pkg/__init__.py" not in zf.namelist()
