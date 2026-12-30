"""Overlapping globs must use the strongest matching pattern."""

from pathlib import Path

import pytest

from pdm.backend.wheel import WheelBuilder


@pytest.mark.parametrize(
    ("includes", "excludes", "expected"),
    [
        (["pkg/data.json", "*.json", "**/*.json"], ["pkg/*.json"], True),
        (["**/*.json", "pkg/data.json"], ["pkg/*.json"], True),
        (["pkg/*.json"], ["pkg/data.json", "**/*.json"], False),
        (["pkg/*.json"], ["**/*.json", "pkg/data.json"], False),
        (["pkg/*.json", "**/*.json"], ["pkg/*.json"], False),
    ],
)
def test_overlapping_glob_specificity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    includes: list[str],
    excludes: list[str],
    expected: bool,
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "example"\nversion = "1.0"\n'
    )
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/data.json").write_text("{}")
    with WheelBuilder(tmp_path) as builder:
        # Force both expansion orders, independent of PYTHONHASHSEED.
        monkeypatch.setattr(
            builder, "_get_include_and_exclude", lambda: (includes, excludes)
        )
        selected, rejected = builder._get_include_and_exclude_paths()
    assert ("pkg/data.json" in selected) is expected
    assert ("pkg/data.json" in rejected) is not expected
