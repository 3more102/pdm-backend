import tarfile

import pytest

from pdm.backend import build_sdist


@pytest.mark.parametrize("name", ["demo-module"])
@pytest.mark.parametrize("existing", [False, True])
def test_failed_sdist_preserves_destination(
    fixture_project, dist, monkeypatch, existing
):
    dist.mkdir()
    target = dist / "demo_module-0.1.0.tar.gz"
    if existing:
        build_sdist(str(dist))
        previous = target.read_bytes()
    addfile = tarfile.TarFile.addfile

    def failing_addfile(self, tarinfo, *args, **kwargs):
        if tarinfo.name.endswith("/PKG-INFO"):
            raise OSError("simulated write failure")
        return addfile(self, tarinfo, *args, **kwargs)

    with monkeypatch.context() as mp:
        mp.setattr(tarfile.TarFile, "addfile", failing_addfile)
        with pytest.raises(OSError, match="simulated write failure"):
            build_sdist(str(dist))
    if existing:
        assert target.read_bytes() == previous
    else:
        assert not target.exists()
    assert sorted(p.name for p in dist.iterdir()) == ([target.name] if existing else [])

    # A successful retry publishes a complete readable archive.
    assert build_sdist(str(dist)) == target.name
    with tarfile.open(target) as tar:
        assert "demo_module-0.1.0/PKG-INFO" in tar.getnames()
