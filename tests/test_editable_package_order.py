"""Check deterministic bootstrap ordering across Python hash seeds."""

import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from pdm.backend import config


@pytest.mark.parametrize("package_dir", ["", "src"])
def test_editables_bootstrap_reproducible(tmp_path: Path, package_dir: str) -> None:
    project = tmp_path / "project"
    packages = ["zeta_pkg", "alpha_pkg", "beta_pkg"]
    for name in packages:
        directory = project / package_dir / name
        directory.mkdir(parents=True)
        (directory / "__init__.py").write_text("", encoding="utf-8")

    includes = ", ".join(repr(f"{package_dir}/{p}".strip("/")) for p in packages)
    (project / "pyproject.toml").write_text(
        "[project]\nname = 'multi-editable'\nversion = '1.0'\n"
        "[tool.pdm.build]\neditable-backend = 'editables'\n"
        f"package-dir = {package_dir!r}\nincludes = [{includes}]\n",
        encoding="utf-8",
    )
    env = dict(
        os.environ,
        PYTHONPATH=str(Path(config.__file__).resolve().parents[2]),
        SOURCE_DATE_EPOCH="1600000000",
    )
    wheels = []
    for seed in ["1", "2", "3", "4", "5"]:
        out = tmp_path / seed
        out.mkdir()
        subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "from pdm.backend import build_editable; "
                    "import sys; build_editable(sys.argv[1])"
                ),
                str(out),
            ],
            env=dict(env, PYTHONHASHSEED=seed),
            cwd=project,
            check=True,
            capture_output=True,
        )
        wheels.append(next(out.glob("*.whl")))
    expected = [
        f"F.map_module({name!r}, "
        f"{str((project / package_dir / name / '__init__.py').resolve())!r})"
        for name in sorted(packages)
    ]
    for wheel in wheels:
        with zipfile.ZipFile(wheel) as zip_file:
            bootstrap = zip_file.read("_editable_impl_multi_editable.py").decode()
            assert bootstrap.splitlines()[2:] == expected
    assert len({wheel.read_bytes() for wheel in wheels}) == 1
