import tarfile
import zipfile
from pathlib import Path

import pytest

import pdm.backend as api
from pdm.backend.structures import FileMap


@pytest.mark.parametrize(
    "key", ["pkg/./data.txt", "./pkg/data.txt", "pkg/sub/../data.txt"]
)
@pytest.mark.parametrize("operation", ["del", "pop"])
def test_filemap_removal_uses_normalized_key(
    tmp_path: Path, key: str, operation: str
) -> None:
    files = FileMap()
    data = tmp_path / "data.txt"
    keep = tmp_path / "keep.txt"
    files["pkg/data.txt"] = data
    files["pkg/keep.txt"] = keep

    assert files[key] == data
    if operation == "del":
        del files[key]
    else:
        assert files.pop(key) == data
        assert files.pop(key, None) is None

    assert key not in files
    assert list(files.items()) == [("pkg/keep.txt", keep)]


@pytest.mark.parametrize("target", ["wheel", "sdist"])
def test_build_hook_can_remove_file_by_equivalent_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    root = tmp_path / "project"
    package = root / "pkg"
    package.mkdir(parents=True)
    (root / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n',
        encoding="utf-8",
    )
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "keep.txt").write_text("keep", encoding="utf-8")
    (package / "omit.txt").write_text("omit", encoding="utf-8")
    (root / "pdm_build.py").write_text(
        "def pdm_build_update_files(context, files):\n"
        "    key = 'pkg/./omit.txt'\n"
        "    assert key in files\n"
        "    del files[key]\n",
        encoding="utf-8",
    )

    monkeypatch.chdir(root)
    dest = tmp_path / "dist"
    if target == "wheel":
        artifact = dest / api.build_wheel(str(dest))
        with zipfile.ZipFile(artifact) as archive:
            names = archive.namelist()
            assert "pkg/omit.txt" not in names
            assert archive.read("pkg/keep.txt") == b"keep"
            record = archive.read("demo-1.0.dist-info/RECORD").decode()
            assert "pkg/omit.txt" not in record
    else:
        artifact = dest / api.build_sdist(str(dest))
        with tarfile.open(artifact) as archive:
            names = archive.getnames()
            assert "demo-1.0/pkg/omit.txt" not in names
            assert "demo-1.0/pkg/keep.txt" in names
