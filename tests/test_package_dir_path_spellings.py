import zipfile
from pathlib import Path

import pytest

from pdm import backend


@pytest.mark.parametrize(
    "package_dir", ["src", "src/", "./src", "./src//", "src/.", "src/./"]
)
def test_package_dir_spellings_keep_wheel_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, package_dir: str
) -> None:
    project = tmp_path / "project"
    for path, data in {
        "src/pkg/__init__.py": b"VALUE = 3\n",
        "src/pkg/data.txt": b"data",
        "src_extra/keep.txt": b"other",
        "pyproject.toml": (
            "[project]\nname = 'spelling-test'\nversion = '1.0'\n"
            "[tool.pdm.build]\n"
            f"package-dir = {package_dir!r}\n"
            "includes = ['src/pkg', 'src_extra/keep.txt']\n"
        ).encode(),
    }.items():
        file = project / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    monkeypatch.chdir(project)
    dist = tmp_path / "dist"
    wheel = dist / backend.build_wheel(str(dist))
    with zipfile.ZipFile(wheel) as archive:
        assert archive.read("pkg/__init__.py") == b"VALUE = 3\n"
        assert archive.read("pkg/data.txt") == b"data"
        assert archive.read("src_extra/keep.txt") == b"other"
        assert "src/pkg/__init__.py" not in archive.namelist()
