import shutil
import zipfile

import pytest

from pdm.backend import build_wheel
from tests import FIXTURES

HOOK = """
from pathlib import Path
from setuptools.command.build_py import build_py

class GeneratedBuild(build_py):
    def run(self):
        super().run()
        generated = Path(self.build_lib) / "my_package" / "generated.py"
        generated.parent.mkdir(parents=True, exist_ok=True)
        generated.write_text("value = 42\\n")

def add_generated_hook(context, setup_kwargs):
    setup_kwargs["cmdclass"] = {"build_py": GeneratedBuild}
"""


@pytest.mark.parametrize("layout", ["", "src"])
@pytest.mark.parametrize("purelib", [False, True])
def test_setuptools_pure_generated_module(tmp_path, monkeypatch, layout, purelib):
    monkeypatch.chdir(tmp_path)
    package = tmp_path / layout / "my_package"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("value = 1\n")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="example"\nversion="1"\n[tool.pdm.build]\n'
        f"run-setuptools=true\nis-purelib={str(purelib).lower()}\n"
    )
    hook = HOOK.replace("add_generated_hook", "pdm_build_update_setup_kwargs")
    (tmp_path / "pdm_build.py").write_text(hook)
    dist = tmp_path / "dist"
    filename = build_wheel(str(dist))
    with zipfile.ZipFile(dist / filename) as archive:
        assert archive.read("my_package/__init__.py") == b"value = 1\n"
        assert archive.read("my_package/generated.py") == b"value = 42\n"


def test_setuptools_extension_build_output_preserved(tmp_path, monkeypatch):
    project = tmp_path / "project"
    shutil.copytree(FIXTURES / "projects/demo-cextension-in-src", project)
    monkeypatch.chdir(project)
    hook = project / "pdm_build.py"
    hook.write_text(
        hook.read_text()
        + HOOK
        + """
_original = pdm_build_update_setup_kwargs
def pdm_build_update_setup_kwargs(context, setup_kwargs):
    _original(context, setup_kwargs)
    add_generated_hook(context, setup_kwargs)
"""
    )
    dist = project / "dist"
    filename = build_wheel(str(dist))
    with zipfile.ZipFile(dist / filename) as archive:
        assert archive.read("my_package/generated.py") == b"value = 42\n"
        assert any(
            p.startswith("my_package/hello.") and p.endswith((".so", ".pyd"))
            for p in archive.namelist()
        )
