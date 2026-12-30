from __future__ import annotations

import tarfile
from pathlib import Path

import pytest

from pdm.backend.config import tomllib
from pdm.backend.sdist import SdistBuilder


@pytest.mark.parametrize("local_collision", [False, True])
@pytest.mark.parametrize("same_source", [False, True])
def test_external_metadata_archive_paths(
    tmp_path: Path, local_collision: bool, same_source: bool
) -> None:
    repo = tmp_path / "repo"
    project = repo / "packages" / "demo"
    project.mkdir(parents=True)
    readme = repo / "NOTICE.md"
    license_file = readme if same_source else repo / "packages" / "NOTICE.md"
    readme.write_text("README material\n", encoding="utf-8")
    if not same_source:
        license_file.write_text("License material\n", encoding="utf-8")
    license_ref = "../../NOTICE.md" if same_source else "../NOTICE.md"
    config = f'''[project]
name = "demo"
version = "1.0"
readme = "../../NOTICE.md"
license = {{file = "{license_ref}"}}

[tool.pdm.build]
source-includes = [".pdm-external/NOTICE.md"]
'''
    pyproject = project / "pyproject.toml"
    pyproject.write_text(config, encoding="utf-8")
    if local_collision:
        local_file = project / ".pdm-external" / "NOTICE.md"
        local_file.parent.mkdir()
        local_file.write_text("Local included payload\n", encoding="utf-8")
    with SdistBuilder(project) as builder:
        artifact = builder.build(str(tmp_path / "dist"))

    with tarfile.open(artifact, "r:gz") as tar:

        def read(name: str) -> bytes:
            result = tar.extractfile("demo-1.0/" + name)
            assert result is not None
            return result.read()

        data = tomllib.loads(read("pyproject.toml").decode())["project"]
        readme_path = data["readme"]
        license_path = data["license"]["file"]
        assert read(readme_path) == readme.read_bytes()
        assert read(license_path) == license_file.read_bytes()
        if same_source:
            assert readme_path == license_path
        else:
            assert readme_path != license_path
        if local_collision:
            assert read(".pdm-external/NOTICE.md") == local_file.read_bytes()
        assert len(tar.getnames()) == len(set(tar.getnames()))
        assert all(".." not in Path(name).parts for name in tar.getnames())
    assert pyproject.read_text(encoding="utf-8") == config
