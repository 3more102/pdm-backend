from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

import pdm.backend as api


@pytest.mark.parametrize(
    ("path", "relative_to", "expected"),
    [
        ("${BUILD_DIR}/generated/**/*.h", "${BUILD_DIR}/generated", "nested/hello.h"),
        ("${BUILD_DIR}/generated/**/*.h", "${BUILD_DIR}", "generated/nested/hello.h"),
        ("${BUILD_DIR}/generated/**/*.h", None, "hello.h"),
        ("headers/**/*.h", "headers", "nested/source.h"),
    ],
)
def test_wheel_data_generated_relative_to(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    relative_to: str | None,
    expected: str,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "demo.py").write_text("VALUE = 42\n")
    (project / "headers" / "nested").mkdir(parents=True)
    (project / "headers" / "nested" / "source.h").write_text("source\n")
    relative = f', relative-to = "{relative_to}"' if relative_to is not None else ""
    (project / "pyproject.toml").write_text(
        '[project]\nname = "example"\nversion = "0.1.0"\n'
        "[tool.pdm.build.wheel-data]\n"
        f'include = [{{path = "{path}"{relative}}}]\n'
    )
    (project / "pdm_build.py").write_text(
        "def pdm_build_initialize(context):\n"
        "    directory = context.ensure_build_dir() / 'generated' / 'nested'\n"
        "    directory.mkdir(parents=True, exist_ok=True)\n"
        "    (directory / 'hello.h').write_text('generated\\n')\n"
    )
    monkeypatch.chdir(project)
    dist = tmp_path / "dist"
    wheel = api.build_wheel(str(dist))
    with zipfile.ZipFile(dist / wheel) as archive:
        prefix = "example-0.1.0.data/include/"
        names = [name for name in archive.namelist() if name.startswith(prefix)]
        assert names == [prefix + expected]
        assert archive.read(names[0]).decode() == (
            "generated\n" if path.startswith("${BUILD_DIR}") else "source\n"
        )
