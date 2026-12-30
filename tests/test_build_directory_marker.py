import tarfile
import zipfile
from pathlib import Path

import pytest

from pdm.backend import build_editable, build_sdist, build_wheel


@pytest.mark.parametrize("target", ["wheel", "editable", "sdist"])
@pytest.mark.parametrize("source_gitignore", [False, True])
def test_build_marker_not_packaged(tmp_path, monkeypatch, target, source_gitignore):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").touch()
    includes = '["pkg", ".gitignore"]' if source_gitignore else '["pkg"]'
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="fixture"\nversion="1.0"\n'
        f"[tool.pdm.build]\nincludes = {includes}\n"
    )
    if source_gitignore:
        (tmp_path / ".gitignore").write_text("source marker\n")
    (tmp_path / "pdm_build.py").write_text(
        "def pdm_build_initialize(context):\n"
        "    root = context.ensure_build_dir()\n"
        "    (root / 'generated.txt').write_text('generated output')\n"
        "    (root / 'nested').mkdir()\n"
        "    (root / 'nested' / '.gitignore').write_text('nested data')\n"
    )
    dist = str(tmp_path / "dist")
    build = {"wheel": build_wheel, "editable": build_editable, "sdist": build_sdist}[
        target
    ]
    artifact = Path(dist) / build(dist)
    assert (tmp_path / ".pdm-build" / ".gitignore").read_text() == "*\n"
    if target == "sdist":
        with tarfile.open(artifact) as archive:
            files = {
                x.name.split("/", 1)[1]: archive.extractfile(x).read()
                for x in archive.getmembers()
                if x.isfile()
            }
    else:
        with zipfile.ZipFile(artifact) as archive:
            files = {name: archive.read(name) for name in archive.namelist()}
    if source_gitignore:
        assert files[".gitignore"].decode().splitlines() == ["source marker"]
    else:
        assert ".gitignore" not in files
    assert files["generated.txt"] == b"generated output"
    assert files["nested/.gitignore"] == b"nested data"
