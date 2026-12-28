from __future__ import annotations

from itertools import permutations
from pathlib import Path

import pytest

from pdm.backend.base import Builder


@pytest.mark.parametrize(
    "includes,excludes,expected",
    [
        (["data/abc.py", "data/*.py"], ["data/[a]bc.py"], True),
        (["data/[a]bc.py"], ["data/abc.py", "data/**"], False),
        (["data/abc.py", "data/*.py"], ["data/abc.py"], False),
    ],
)
def test_overlapping_globs_keep_most_specific_pattern(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    includes: list[str],
    excludes: list[str],
    expected: bool,
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data/abc.py").write_text("value = 1\n")
    (tmp_path / "data/other.py").write_text("value = 2\n")
    target = str(Path("data/abc.py"))
    b = Builder.__new__(Builder)
    for inc in permutations(includes):
        for exc in permutations(excludes):
            monkeypatch.setattr(
                Builder,
                "_get_include_and_exclude",
                lambda self, inc=inc, exc=exc: (inc, exc),
            )
            found, removed = b._get_include_and_exclude_paths()
            assert (target in found) is expected
            assert (target in removed) is not expected
