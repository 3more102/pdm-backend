from pathlib import Path
from zipfile import ZipFile

import pytest

from pdm.backend import build_wheel


@pytest.mark.parametrize(
    ("includes", "files", "expected"),
    [
        ('includes = ["chosen.py"]', ("chosen", "other"), ("chosen",)),
        (
            'includes = ["chosen_*.py"]',
            ("chosen_one", "chosen_two", "other"),
            ("chosen_one", "chosen_two"),
        ),
        ("", ("first", "second"), ("first", "second")),
        ("", ("only",), ("only",)),
    ],
)
def test_setuptools_build_uses_configured_modules(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    includes: str,
    files: tuple[str, ...],
    expected: tuple[str, ...],
) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[project]\nname = "demo-module"\nversion = "1.0"\n'
        'description = "demo"\n'
        f"[tool.pdm.build]\nrun-setuptools = true\n{includes}\n",
        encoding="utf-8",
    )
    for module in files:
        (root / f"{module}.py").write_text(f"NAME = {module!r}\n", encoding="utf-8")

    monkeypatch.chdir(root)
    dist = tmp_path / "dist"
    wheel = build_wheel(str(dist))
    with ZipFile(dist / wheel) as archive:
        assert {name for name in archive.namelist() if name.endswith(".py")} == {
            f"{module}.py" for module in expected
        }
        for module in expected:
            assert archive.read(f"{module}.py") == f"NAME = {module!r}\n".encode()
