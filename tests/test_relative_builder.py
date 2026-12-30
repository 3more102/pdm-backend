from __future__ import annotations

import tarfile
import zipfile
from pathlib import Path

import pytest

from pdm.backend.editable import EditableBuilder
from pdm.backend.sdist import SdistBuilder
from pdm.backend.wheel import WheelBuilder


@pytest.mark.parametrize("name", ["demo-package"])
@pytest.mark.parametrize("builder_cls", [WheelBuilder, SdistBuilder, EditableBuilder])
@pytest.mark.parametrize("relative", [True, False])
def test_builder_location_spelling(
    fixture_project: Path,
    dist: Path,
    monkeypatch: pytest.MonkeyPatch,
    builder_cls: type,
    relative: bool,
) -> None:
    parent = fixture_project.parent
    monkeypatch.chdir(parent)
    location = Path(fixture_project.name) if relative else fixture_project

    with builder_cls(location) as builder:
        artifact = builder.build(str(dist))
        assert artifact.is_file()

    assert Path.cwd() == parent
    if builder_cls is SdistBuilder:
        with tarfile.open(artifact, "r:gz") as archive:
            names = archive.getnames()
        assert any(name.endswith("/my_package/__init__.py") for name in names)
    elif builder_cls is WheelBuilder:
        with zipfile.ZipFile(artifact) as archive:
            assert "my_package/__init__.py" in archive.namelist()
    else:
        with zipfile.ZipFile(artifact) as archive:
            proxy = next(
                name
                for name in archive.namelist()
                if name.startswith("_editable_impl_") and name.endswith(".py")
            )
            assert (
                repr(str(fixture_project / "my_package" / "__init__.py"))
                in archive.read(proxy).decode()
            )
