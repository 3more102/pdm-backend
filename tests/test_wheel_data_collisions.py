from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import pytest

from pdm.backend.wheel import WheelBuilder


def make_project(root: Path, wheel_data: str) -> Path:
    project = root / "project"
    project.mkdir()
    (project / "demo.py").write_text("VALUE = 1\n", encoding="utf-8")
    (project / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        "[tool.pdm.build.wheel-data]\n" + wheel_data,
        encoding="utf-8",
    )
    (project / "assets/a").mkdir(parents=True)
    (project / "assets/b").mkdir()
    (project / "assets/a/data.txt").write_text("first\n", encoding="utf-8")
    (project / "assets/b/data.txt").write_text("second\n", encoding="utf-8")
    return project


def build(project: Path, dist: Path) -> Path:
    with WheelBuilder(project) as builder:
        return builder.build(str(dist))


def test_overlapping_wheel_data_patterns_include_each_file_once(tmp_path: Path) -> None:
    project = make_project(
        tmp_path,
        'data = ["assets/a/*.txt", "assets/a/data.txt", "assets/a/data.txt"]\n',
    )
    wheel_path = build(project, tmp_path / "dist")
    member = "demo-1.0.data/data/data.txt"
    with zipfile.ZipFile(wheel_path) as zf:
        assert zf.namelist().count(member) == 1
        rows = list(
            csv.reader(io.StringIO(zf.read("demo-1.0.dist-info/RECORD").decode()))
        )
        assert sum(row[0] == member for row in rows) == 1
        assert zf.read(member) == b"first\n"


def test_conflicting_flattened_wheel_data_rejected(tmp_path: Path) -> None:
    project = make_project(tmp_path, 'data = ["assets/**/*.txt"]\n')
    with pytest.raises(ValueError, match=r"wheel-data.*demo-1\.0\.data/data/data\.txt"):
        build(project, tmp_path / "dist")
    assert not list((tmp_path / "dist").glob("*.whl"))


def test_relative_to_preserves_distinct_wheel_data_destinations(tmp_path: Path) -> None:
    project = make_project(
        tmp_path,
        'data = [{path = "assets/**/*.txt", relative-to = "assets"}]\n',
    )
    wheel_path = build(project, tmp_path / "dist")
    with zipfile.ZipFile(wheel_path) as zf:
        assert zf.read("demo-1.0.data/data/a/data.txt") == b"first\n"
        assert zf.read("demo-1.0.data/data/b/data.txt") == b"second\n"


def test_same_source_in_different_schemes_is_allowed(tmp_path: Path) -> None:
    project = make_project(
        tmp_path,
        'data = ["assets/a/data.txt"]\ninclude = ["assets/a/data.txt"]\n',
    )
    wheel_path = build(project, tmp_path / "dist")
    with zipfile.ZipFile(wheel_path) as zf:
        assert zf.read("demo-1.0.data/data/data.txt") == b"first\n"
        assert zf.read("demo-1.0.data/include/data.txt") == b"first\n"
